"""
GUI Agent V2 - Actor 核心逻辑

Actor 负责"执行"：
1. 接收 Planner 的自然语言指令（如 "点击搜索框"）
2. 观察截图，定位具体位置
3. 生成精确的设备动作（如 click(x=100, y=200)）

输出：DeviceAction（包含 action_type, x, y, text 等）
"""

import json
import os
from typing import Dict, Any, Optional, AsyncGenerator

from ..models import DeviceAction, ActionType, CoordinateSystem, ReasoningDeltaEvent, ActionEvent, get_screen_resolution

from ..utils.llm_client import VLMClient, LLMConfig
from ..utils.image_utils import resize_screenshot, draw_action_visualization
from useit_ai_run.utils.logger_utils import LoggerUtils


# ==================== Prompt 模板 ====================

ACTOR_SYSTEM_PROMPT = """You are a helpful assistant for computer-use tasks to navigate the {os_name} desktop screen.

You have access to a set of functions that allow you to interact with a computer environment following the user's instruction.
You can only interact with the desktop GUI via the mouse and keyboard.

The available action space is:
{action_space}

Generate the action in JSON format. **Do not output any other text or ask for clarification**."""


ACTOR_ACTION_SPACE = """## Mouse - Click
- click(x, y): Left click at the specified coordinates
- right_click(x, y): Right click at the specified coordinates
- middle_click(x, y): Middle click at the specified coordinates
- double_click(x, y, button?): Double click (button: "left"|"right"|"middle", default "left")

## Mouse - Press/Release
- mouse_down(button?, x?, y?): Press and hold mouse button (button: "left"|"right"|"middle")
- mouse_up(button?, x?, y?): Release mouse button

## Mouse - Move/Drag/Scroll
- move(x, y): Move mouse to coordinates
- drag(x, y, end_x, end_y): Drag from (x,y) to (end_x,end_y). Or use path: [[x1,y1],[x2,y2],...]
- scroll(x, y, scroll_x, scroll_y): Scroll at position (x,y). Positive scroll_y = scroll down.

## Keyboard
- type(text): Type the specified text
- key(key_name): Press and release a single key (e.g., "enter", "tab", "escape", "backspace")
- hotkey(keys): Press a key combination (e.g., keys: ["ctrl", "c"] or ["ctrl", "shift", "s"])
- key_down(key): Press and hold a key (e.g., "shift")
- key_up(key): Release a held key (e.g., "shift")

## System
- wait(ms): Wait for specified milliseconds
- stop(): Indicate that the task is complete"""


ACTOR_USER_PROMPT = """The user instruction is:
{instruction}

Look at the screenshot and generate the appropriate action to accomplish this instruction.

Output Format (JSON only):
{{
    "reasoning": str,  # Brief explanation of why you chose this action
    "action": {{
        "type": str,  # One of: click|right_click|middle_click|double_click|mouse_down|mouse_up|move|drag|scroll|type|key|hotkey|key_down|key_up|wait|stop
        "x": int | null,  # X coordinate
        "y": int | null,  # Y coordinate
        "text": str | null,  # Text to type (for type action)
        "key": str | null,  # Key name (for key/key_down/key_up action)
        "keys": [str] | null,  # Key combination (for hotkey, e.g. ["ctrl", "c"])
        "button": str | null,  # Mouse button: "left"|"right"|"middle" (for double_click/mouse_down/mouse_up)
        "scroll_x": int | null,  # Horizontal scroll amount
        "scroll_y": int | null,  # Vertical scroll amount (positive = down)
        "end_x": int | null,  # Drag end X coordinate
        "end_y": int | null,  # Drag end Y coordinate
        "path": [[int,int]] | null,  # Drag polyline path
        "ms": int | null  # Milliseconds to wait (for wait action)
    }}
}}

Now generate the action:"""


class Actor:
    """
    GUI Agent Actor
    
    负责将自然语言指令转换为具体的设备动作。
    """
    
    def __init__(
        self,
        model: str = "gemini-3-flash-preview",
        api_keys: Optional[Dict[str, str]] = None,
        max_tokens: int = 4096,  # 增加默认值到 4096，避免 Gemini MAX_TOKENS 截断问题
        temperature: float = 0.0,
        screen_max_side: int = 1024,
        os_name: str = "Windows",
        node_id: str = "",  # 用于日志标识
    ):
        self.model = model
        self.os_name = os_name
        self.screen_max_side = screen_max_side
        self.node_id = node_id
        self.logger = LoggerUtils(component_name="Actor")
        
        # 判断是否是 Gemini 模型（输出千分位坐标）
        self.is_gemini_model = "gemini" in model.lower()
        
        # 初始化 VLM 客户端（带角色标识）
        config = LLMConfig(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            role="actor",  # 标识这是 Actor
            node_id=node_id,
        )
        self.vlm = VLMClient(config=config, api_keys=api_keys, logger=self.logger)
    
    def set_node_id(self, node_id: str):
        """更新节点 ID（用于日志）"""
        self.node_id = node_id
        self.vlm.config.node_id = node_id
    
    async def act(
        self,
        instruction: str,
        screenshot_path: str,
        log_dir: Optional[str] = None,
        visualize: bool = True,
    ) -> tuple[DeviceAction, str, Dict[str, int]]:
        """
        非流式执行
        
        Args:
            instruction: Planner 给出的自然语言指令
            screenshot_path: 当前截图路径
            log_dir: 日志目录
            visualize: 是否生成可视化图片（十字准星标记点击位置）
            
        Returns:
            (DeviceAction, reasoning_text, token_usage)
        """
        # 准备截图
        resized_path = self._prepare_screenshot(screenshot_path, log_dir)
        
        # 构建提示
        system_prompt = ACTOR_SYSTEM_PROMPT.format(
            os_name=self.os_name,
            action_space=ACTOR_ACTION_SPACE,
        )
        user_prompt = ACTOR_USER_PROMPT.format(instruction=instruction)
        
        # 调用 VLM
        response = await self.vlm.call(
            prompt=user_prompt,
            system_prompt=system_prompt,
            screenshot_path=resized_path,
            log_dir=log_dir,
        )
        
        # 解析响应
        action, reasoning, parse_error = self._parse_response(response["content"])
        
        # 如果解析失败，抛出异常
        if parse_error:
            raise ValueError(f"Actor 解析失败: {parse_error}")
        
        # 生成可视化图片
        if visualize and log_dir:
            self._visualize_action(screenshot_path, action, log_dir)
        
        return action, reasoning, response.get("token_usage", {})
    
    async def act_streaming(
        self,
        instruction: str,
        screenshot_path: str,
        log_dir: Optional[str] = None,
        visualize: bool = True,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式执行
        
        Args:
            instruction: Planner 给出的自然语言指令
            screenshot_path: 当前截图路径
            log_dir: 日志目录
            visualize: 是否生成可视化图片（十字准星标记点击位置）
        
        Yields:
            ReasoningDeltaEvent - 推理过程增量
            ActionEvent - 生成的动作
        """
        # 准备截图
        resized_path = self._prepare_screenshot(screenshot_path, log_dir)
        
        # 构建提示
        system_prompt = ACTOR_SYSTEM_PROMPT.format(
            os_name=self.os_name,
            action_space=ACTOR_ACTION_SPACE,
        )
        user_prompt = ACTOR_USER_PROMPT.format(instruction=instruction)
        
        full_content = ""
        
        # 流式调用 VLM
        async for chunk in self.vlm.stream(
            prompt=user_prompt,
            system_prompt=system_prompt,
            screenshot_path=resized_path,
            log_dir=log_dir,
        ):
            if chunk["type"] == "delta":
                raw_content = chunk["content"]
                # 详细日志：记录原始 content 的类型
                self.logger.logger.debug(
                    f"[Actor.stream] chunk content type={type(raw_content).__name__}, "
                    f"preview={str(raw_content)[:100] if raw_content else 'None'}"
                )
                content = raw_content
                # 确保 content 是字符串
                if isinstance(content, list):
                    self.logger.logger.debug(f"[Actor.stream] Converting list with {len(content)} items to str")
                    content = "".join(str(c) for c in content)
                elif not isinstance(content, str):
                    self.logger.logger.debug(f"[Actor.stream] Converting {type(content).__name__} to str")
                    content = str(content)
                full_content += content
                yield ReasoningDeltaEvent(content=content, source="actor").to_dict()
                
            elif chunk["type"] == "complete":
                # 解析完整响应
                action, reasoning, parse_error = self._parse_response(full_content)
                
                # 如果解析失败，返回错误事件而不是 stop 动作
                if parse_error:
                    self.logger.logger.error(f"[Actor] 解析响应失败: {parse_error}, 原始内容: {full_content[:500]}")
                    yield {"type": "error", "content": f"Actor 解析失败: {parse_error}"}
                    return
                
                # 生成可视化图片
                visualization_path = None
                if visualize and log_dir:
                    visualization_path = self._visualize_action(screenshot_path, action, log_dir)
                
                yield ActionEvent(actions=[action]).to_dict()
                yield {
                    "type": "actor_complete",
                    "action": action.to_dict(),
                    "reasoning": reasoning,
                    "token_usage": chunk.get("token_usage", {}),
                    "visualization_path": visualization_path,
                }
                
            elif chunk["type"] == "error":
                yield {"type": "error", "content": chunk["content"]}
    
    def _prepare_screenshot(self, screenshot_path: str, log_dir: Optional[str]) -> str:
        """准备截图（调整大小）"""
        if not screenshot_path or not os.path.exists(screenshot_path):
            raise ValueError(f"截图文件不存在: {screenshot_path}")
        
        if log_dir:
            output_path = os.path.join(log_dir, "actor_screenshot.png")
        else:
            output_path = screenshot_path.replace(".png", "_actor_resized.png")
        
        return resize_screenshot(screenshot_path, output_path, self.screen_max_side)
    
    def _visualize_action(
        self,
        screenshot_path: str,
        action: DeviceAction,
        log_dir: str,
    ) -> Optional[str]:
        """
        生成动作可视化图片（在原始截图上绘制十字准星）
        
        Args:
            screenshot_path: 原始截图路径
            action: 解析后的动作
            log_dir: 日志目录
            
        Returns:
            可视化图片路径，如果不需要可视化则返回 None
        """
        try:
            # 只对有坐标的动作进行可视化
            if action.x is None or action.y is None:
                return None
            
            output_path = os.path.join(log_dir, "action_visualization.png")
            
            visualization_path = draw_action_visualization(
                image_path=screenshot_path,
                action_dict=action.to_dict(),
                output_path=output_path,
            )
            
            self.logger.logger.info(
                f"[Actor] 生成可视化图片: {visualization_path}, "
                f"坐标: ({action.x}, {action.y}), "
                f"坐标系: {action.coordinate_system.value}"
            )
            
            return visualization_path
            
        except Exception as e:
            self.logger.logger.warning(f"[Actor] 生成可视化图片失败: {e}")
            return None
    
    def _parse_response(self, response: str) -> tuple[DeviceAction, str, Optional[str]]:
        """
        解析 LLM 响应为 DeviceAction
        
        Returns:
            (DeviceAction, reasoning, error_message)
            - 如果解析成功，error_message 为 None
            - 如果解析失败，返回 stop 动作和错误信息
        """
        try:
            parsed = self._extract_json(response)
            
            reasoning = parsed.get("reasoning", "")
            action_dict = parsed.get("action", {})
            
            # 检查 action_dict 是否有效
            if not action_dict:
                return DeviceAction.stop(), reasoning, f"响应中缺少 action 字段: {response[:200]}"
            
            # 解析动作类型 (支持别名)
            action_type_str = action_dict.get("type", "").lower().strip()

            if not action_type_str:
                return DeviceAction.stop(), reasoning, f"action 中缺少 type 字段: {response[:200]}"

            # 别名映射表
            action_type_aliases = {
                "click": "click", "left_click": "click",
                "right_click": "right_click", "rightclick": "right_click",
                "middle_click": "middle_click", "middleclick": "middle_click",
                "double_click": "double_click", "doubleclick": "double_click",
                "mouse_down": "mouse_down", "mousedown": "mouse_down",
                "mouse_up": "mouse_up", "mouseup": "mouse_up",
                "move": "move", "mouse_move": "move", "move_cursor": "move",
                "drag": "drag", "drag_to": "drag",
                "scroll": "scroll",
                "type": "type", "type_text": "type",
                "key": "key", "press_key": "key", "press": "key",
                "hotkey": "hotkey", "key_combination": "hotkey",
                "key_down": "key_down", "keydown": "key_down",
                "key_up": "key_up", "keyup": "key_up",
                "wait": "wait",
                "stop": "stop", "finished": "stop",
                "screenshot": "screenshot",
            }

            canonical = action_type_aliases.get(action_type_str, action_type_str)
            try:
                action_type = ActionType(canonical)
            except ValueError:
                self.logger.logger.warning(f"未知动作类型: {action_type_str}")
                return DeviceAction.stop(), reasoning, f"未知动作类型: {action_type_str}"

            # 确定坐标系：Gemini 模型输出千分位坐标，其他模型输出屏幕坐标
            coordinate_system = (
                CoordinateSystem.NORMALIZED_1000
                if self.is_gemini_model
                else CoordinateSystem.SCREEN_PIXEL
            )

            # 解析 keys 字段 (hotkey)
            keys_raw = action_dict.get("keys")
            keys = None
            if keys_raw:
                if isinstance(keys_raw, list):
                    keys = [str(k) for k in keys_raw]
                elif isinstance(keys_raw, str):
                    keys = [k.strip() for k in keys_raw.split("+")]

            # 解析 path 字段 (drag polyline)
            path_raw = action_dict.get("path")
            path = None
            if path_raw and isinstance(path_raw, list):
                path = path_raw

            # 构建 DeviceAction
            action = DeviceAction(
                action_type=action_type,
                x=action_dict.get("x"),
                y=action_dict.get("y"),
                text=action_dict.get("text"),
                key=action_dict.get("key"),
                keys=keys,
                button=action_dict.get("button"),
                scroll_x=action_dict.get("scroll_x", 0) or 0,
                scroll_y=action_dict.get("scroll_y", 0) or 0,
                duration_ms=action_dict.get("ms", 0) or 0,
                end_x=action_dict.get("end_x"),
                end_y=action_dict.get("end_y"),
                path=path,
                speed=action_dict.get("speed"),
                coordinate_system=coordinate_system,
            )

            # 将 normalized_1000 坐标转换为屏幕像素坐标
            if coordinate_system == CoordinateSystem.NORMALIZED_1000:
                screen_w, screen_h = get_screen_resolution()
                if action.x is not None:
                    action.x = int(action.x * screen_w / 1000)
                if action.y is not None:
                    action.y = int(action.y * screen_h / 1000)
                if action.end_x is not None:
                    action.end_x = int(action.end_x * screen_w / 1000)
                if action.end_y is not None:
                    action.end_y = int(action.end_y * screen_h / 1000)
                if action.path:
                    action.path = [
                        [int(p[0] * screen_w / 1000), int(p[1] * screen_h / 1000)]
                        for p in action.path if isinstance(p, (list, tuple)) and len(p) >= 2
                    ]
                action.coordinate_system = CoordinateSystem.SCREEN_PIXEL

            return action, reasoning, None  # 成功，无错误
            
        except Exception as e:
            self.logger.logger.error(f"解析 Actor 响应失败: {e}, 原始响应: {response[:300]}")
            return DeviceAction.stop(), f"Parse error: {e}", str(e)
    
    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从文本中提取 JSON"""
        text = text.strip()
        
        # 直接尝试解析
        if text.startswith("{"):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        
        # 尝试从 ```json 块中提取
        import re
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # 尝试提取第一个 { 到最后一个 }
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        
        raise ValueError(f"无法从响应中提取 JSON: {text[:200]}...")
