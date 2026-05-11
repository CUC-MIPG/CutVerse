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
from typing import Dict, Any, Optional, AsyncGenerator, List

from ..models import (
    DeviceAction, ActionType, CoordinateSystem,
    ReasoningDeltaEvent, ActionEvent, parse_action_type,
    get_screen_resolution,
)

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

Look at the screenshot and generate the appropriate action(s) to accomplish this instruction.

You can output multiple actions in the `actions` array when a single logical step requires it.
For example, Ctrl+Click requires three actions: key_down, click, key_up.
For most cases, output a single action in the array.

Output Format (JSON only):
{{
    "reasoning": str,  # Brief explanation of why you chose this action
    "actions": [
        {{
            "action_type": str,  # One of: click|right_click|middle_click|double_click|mouse_down|mouse_up|move|drag|scroll|type|key|hotkey|key_down|key_up|wait|stop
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
    ]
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
    ) -> tuple[List[DeviceAction], str, Dict[str, int]]:
        """
        非流式执行

        Args:
            instruction: Planner 给出的自然语言指令
            screenshot_path: 当前截图路径
            log_dir: 日志目录
            visualize: 是否生成可视化图片（十字准星标记点击位置）

        Returns:
            (List[DeviceAction], reasoning_text, token_usage)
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
        actions, reasoning, parse_error = self._parse_response(response["content"])

        # 如果解析失败，抛出异常
        if parse_error:
            raise ValueError(f"Actor 解析失败: {parse_error}")

        # 生成可视化图片（对第一个有坐标的 action）
        if visualize and log_dir:
            for action in actions:
                if action.x is not None and action.y is not None:
                    self._visualize_action(screenshot_path, action, log_dir)
                    break

        return actions, reasoning, response.get("token_usage", {})
    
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
                actions, reasoning, parse_error = self._parse_response(full_content)

                # 如果解析失败，返回错误事件而不是 stop 动作
                if parse_error:
                    self.logger.logger.error(f"[Actor] 解析响应失败: {parse_error}, 原始内容: {full_content[:500]}")
                    yield {"type": "error", "content": f"Actor 解析失败: {parse_error}"}
                    return

                # 生成可视化图片（对第一个有坐标的 action）
                visualization_path = None
                if visualize and log_dir:
                    for action in actions:
                        if action.x is not None and action.y is not None:
                            visualization_path = self._visualize_action(screenshot_path, action, log_dir)
                            break

                yield ActionEvent(actions=actions).to_dict()
                yield {
                    "type": "actor_complete",
                    "actions": [a.to_dict() for a in actions],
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
    
    def _parse_response(self, response: str) -> tuple[List[DeviceAction], str, Optional[str]]:
        """
        解析 LLM 响应为 List[DeviceAction]

        支持两种格式：
        - 新格式: {"reasoning": ..., "actions": [{...}, ...]}
        - 旧格式: {"reasoning": ..., "action": {...}}  (兼容，转为单元素列表)

        Returns:
            (List[DeviceAction], reasoning, error_message)
            - 如果解析成功，error_message 为 None
            - 如果解析失败，返回 [stop] 动作和错误信息
        """
        try:
            parsed = self._extract_json(response)

            reasoning = parsed.get("reasoning", "")

            # 确定坐标系：Gemini 模型输出千分位坐标，其他模型输出屏幕坐标
            is_normalized = self.is_gemini_model
            coordinate_system = (
                CoordinateSystem.NORMALIZED_1000
                if is_normalized
                else CoordinateSystem.SCREEN_PIXEL
            )

            # 尝试新格式: actions 列表
            actions_list = parsed.get("actions")
            if isinstance(actions_list, list) and actions_list:
                device_actions = []
                for action_dict in actions_list:
                    da = self._parse_single_action(action_dict, coordinate_system)
                    if da is None:
                        return [DeviceAction.stop()], reasoning, f"actions 列表中有无效 action: {action_dict}"
                    device_actions.append(da)
                # 将 normalized_1000 坐标转换为屏幕像素
                if is_normalized:
                    self._convert_actions_to_screen(device_actions)
                return device_actions, reasoning, None

            # 兼容旧格式: 单个 action 对象
            action_dict = parsed.get("action", {})
            if action_dict:
                da = self._parse_single_action(action_dict, coordinate_system, type_field="type")
                if da is None:
                    return [DeviceAction.stop()], reasoning, f"action 解析失败: {response[:200]}"
                if is_normalized:
                    self._convert_actions_to_screen([da])
                return [da], reasoning, None

            return [DeviceAction.stop()], reasoning, f"响应中缺少 actions/action 字段: {response[:200]}"

        except Exception as e:
            self.logger.logger.error(f"解析 Actor 响应失败: {e}, 原始响应: {response[:300]}")
            return [DeviceAction.stop()], f"Parse error: {e}", str(e)

    def _parse_single_action(
        self,
        action_dict: Dict[str, Any],
        coordinate_system: CoordinateSystem,
        type_field: str = "action_type",
    ) -> Optional[DeviceAction]:
        """
        解析单个 action dict 为 DeviceAction

        Args:
            action_dict: 原始 action 字典
            coordinate_system: 坐标系
            type_field: 动作类型字段名 ("action_type" for new format, "type" for legacy)

        Returns:
            DeviceAction 或 None（解析失败）
        """
        # 支持 action_type 和 type 两种字段名
        action_type_str = (
            action_dict.get(type_field, "")
            or action_dict.get("action_type", "")
            or action_dict.get("type", "")
        )
        action_type_str = action_type_str.lower().strip()

        if not action_type_str:
            self.logger.logger.warning(f"action 中缺少类型字段: {action_dict}")
            return None

        action_type = parse_action_type(action_type_str)
        if action_type is None:
            self.logger.logger.warning(f"未知动作类型: {action_type_str}")
            return None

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

        return DeviceAction(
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
    
    @staticmethod
    def _convert_actions_to_screen(actions: List[DeviceAction]) -> None:
        """将 normalized_1000 坐标原地转换为屏幕像素坐标"""
        screen_w, screen_h = get_screen_resolution()
        for da in actions:
            if da.coordinate_system != CoordinateSystem.NORMALIZED_1000:
                continue
            if da.x is not None:
                da.x = int(da.x * screen_w / 1000)
            if da.y is not None:
                da.y = int(da.y * screen_h / 1000)
            if da.end_x is not None:
                da.end_x = int(da.end_x * screen_w / 1000)
            if da.end_y is not None:
                da.end_y = int(da.end_y * screen_h / 1000)
            if da.path:
                da.path = [
                    [int(p[0] * screen_w / 1000), int(p[1] * screen_h / 1000)]
                    for p in da.path if isinstance(p, (list, tuple)) and len(p) >= 2
                ]
            da.coordinate_system = CoordinateSystem.SCREEN_PIXEL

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
