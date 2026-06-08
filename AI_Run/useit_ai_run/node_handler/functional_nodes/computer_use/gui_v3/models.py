"""
GUI Agent V2 - 数据模型定义

所有数据结构的单一真相来源，清晰定义输入输出格式。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


class ActionType(str, Enum):
    """动作类型枚举 - 与 Local Engine GUI_INTERFACE 对齐"""
    # 鼠标 - 点击
    CLICK = "click"                # left_click(x, y)
    RIGHT_CLICK = "right_click"    # right_click(x, y)
    MIDDLE_CLICK = "middle_click"  # middle_click(x, y)
    DOUBLE_CLICK = "double_click"  # double_click(x, y, button?)
    # 鼠标 - 按压/释放
    MOUSE_DOWN = "mouse_down"      # mouse_down(button?, x?, y?)
    MOUSE_UP = "mouse_up"          # mouse_up(button?, x?, y?)
    # 鼠标 - 移动/拖拽/滚动
    MOVE = "move"                  # mouse_move(x, y)
    DRAG = "drag"                  # drag(path | start/end/offset)
    SCROLL = "scroll"              # scroll(dx?, dy?, x?, y?)
    # 键盘
    TYPE = "type"                  # type/type_text(text) - 输入文本
    KEY = "key"                    # key/press_key(key) - 按下并释放单个键
    HOTKEY = "hotkey"              # hotkey/key_combination(keys) - 组合键
    KEY_DOWN = "key_down"          # key_down(key) - 按住不放
    KEY_UP = "key_up"              # key_up(key) - 释放按键
    # 系统
    WAIT = "wait"
    SCREENSHOT = "screenshot"
    STOP = "stop"                  # 任务完成


class CoordinateSystem(str, Enum):
    """
    坐标系枚举

    用于标识坐标的类型，客户端根据此字段进行坐标转换。
    """
    NORMALIZED_1000 = "normalized_1000"  # Gemini 千分位坐标 (0-1000)，需要客户端转换
    SCREEN_PIXEL = "screen_pixel"  # 屏幕像素坐标，可直接使用


# ==================== 坐标转换 ====================

_screen_resolution_cache: Optional[tuple] = None


def set_screen_resolution(width: int, height: int) -> None:
    """
    设置逻辑屏幕分辨率（由 handler 从 local engine 的 uia_data 中提取后调用）。
    必须在 planner/actor 调用 get_screen_resolution() 之前调用。
    """
    global _screen_resolution_cache
    _screen_resolution_cache = (width, height)


def get_screen_resolution() -> tuple:
    """
    获取逻辑屏幕分辨率（缓存结果）。
    优先使用 set_screen_resolution() 设置的值（来自 local engine）。

    返回 (width, height)，与 pynput 坐标系一致。
    """
    global _screen_resolution_cache
    if _screen_resolution_cache is not None:
        return _screen_resolution_cache

    # Fallback: 直接调用 win32api（仅用于开发/测试，正常流程不应走到这里）
    try:
        import win32api
        import win32con
        import logging
        logging.getLogger("models").warning(
            "get_screen_resolution: cache miss, falling back to win32api. "
            "This may cause DPI mismatch — ensure set_screen_resolution() is called first."
        )
        w = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
        h = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
        _screen_resolution_cache = (w, h)
        return (w, h)
    except Exception:
        return (1920, 1080)  # fallback


def convert_action_coords_to_screen(action_dict: Dict[str, Any], screen_w: int, screen_h: int) -> None:
    """
    将 action dict 中的 normalized_1000 坐标原地转换为屏幕像素坐标。

    处理字段: x, y, end_x, end_y, path
    """
    for key in ("x", "y", "end_x", "end_y"):
        val = action_dict.get(key)
        if val is not None:
            scale = screen_w if key.endswith("x") or key == "x" else screen_h
            action_dict[key] = int(val * scale / 1000)

    path = action_dict.get("path")
    if path and isinstance(path, list):
        action_dict["path"] = [
            [int(p[0] * screen_w / 1000), int(p[1] * screen_h / 1000)]
            for p in path if isinstance(p, (list, tuple)) and len(p) >= 2
        ]


# ==================== 模块级函数 ====================

def parse_action_type(action_type_str: str) -> Optional[ActionType]:
    """
    解析动作类型字符串为 ActionType 枚举。

    包含完整别名映射表（click/left_click/rightclick → 正确的 ActionType）。
    供 DeviceAction.from_dict() 和 unified_planner 使用。
    """
    if not action_type_str:
        return None

    action_type_str = action_type_str.lower().strip()

    action_map = {
        # 鼠标 - 点击
        "click": ActionType.CLICK,
        "left_click": ActionType.CLICK,
        "right_click": ActionType.RIGHT_CLICK,
        "rightclick": ActionType.RIGHT_CLICK,
        "middle_click": ActionType.MIDDLE_CLICK,
        "middleclick": ActionType.MIDDLE_CLICK,
        "double_click": ActionType.DOUBLE_CLICK,
        "doubleclick": ActionType.DOUBLE_CLICK,
        # 鼠标 - 按压/释放
        "mouse_down": ActionType.MOUSE_DOWN,
        "mousedown": ActionType.MOUSE_DOWN,
        "mouse_up": ActionType.MOUSE_UP,
        "mouseup": ActionType.MOUSE_UP,
        # 鼠标 - 移动/拖拽/滚动
        "move": ActionType.MOVE,
        "mouse_move": ActionType.MOVE,
        "move_cursor": ActionType.MOVE,
        "drag": ActionType.DRAG,
        "drag_to": ActionType.DRAG,
        "scroll": ActionType.SCROLL,
        # 键盘
        "type": ActionType.TYPE,
        "type_text": ActionType.TYPE,
        "key": ActionType.KEY,
        "press_key": ActionType.KEY,
        "press": ActionType.KEY,
        "hotkey": ActionType.HOTKEY,
        "key_combination": ActionType.HOTKEY,
        "key_down": ActionType.KEY_DOWN,
        "keydown": ActionType.KEY_DOWN,
        "key_up": ActionType.KEY_UP,
        "keyup": ActionType.KEY_UP,
        # 系统
        "wait": ActionType.WAIT,
        "stop": ActionType.STOP,
        "finished": ActionType.STOP,
        "screenshot": ActionType.SCREENSHOT,
    }

    return action_map.get(action_type_str)


@dataclass
class DeviceAction:
    """
    设备动作 - Actor 的输出

    统一的动作格式，可直接发送给执行层。

    坐标系说明：
    - coordinate_system: 标识坐标的类型
    - NORMALIZED_1000: Gemini 输出的千分位坐标 (0-1000)，客户端需要转换：
        actual_x = (x / 1000.0) * screen_width
        actual_y = (y / 1000.0) * screen_height
    - SCREEN_PIXEL: 已经是屏幕像素坐标，可直接使用
    """
    action_type: ActionType
    x: Optional[int] = None
    y: Optional[int] = None
    text: Optional[str] = None
    key: Optional[str] = None
    keys: Optional[List[str]] = None      # hotkey 组合键, e.g. ["ctrl", "c"]
    button: Optional[str] = None          # 鼠标按钮: "left" | "right" | "middle"
    scroll_x: int = 0
    scroll_y: int = 0
    duration_ms: int = 0
    # drag 扩展字段
    end_x: Optional[int] = None           # drag 终点 x
    end_y: Optional[int] = None           # drag 终点 y
    path: Optional[List[List[int]]] = None  # drag 折线路径 [[x1,y1],[x2,y2],...]
    speed: Optional[int] = None           # drag 速度 (像素/秒)
    coordinate_system: CoordinateSystem = CoordinateSystem.SCREEN_PIXEL  # 默认屏幕坐标

    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典格式

        输出格式符合前端 CUAAction 类型定义 + Local Engine GUI_INTERFACE 兼容：
        - type: 动作类型
        - x, y: 坐标
        - text: 输入文本
        - key: 按键名称
        - keys: 组合键列表 (hotkey)
        - button: 鼠标按钮 (right_click, middle_click, mouse_down, mouse_up, double_click)
        - coordinate_system: 坐标系信息（供执行层判断是否需要转换）
        """
        result = {"type": self.action_type.value}

        # 输出 x, y 字段（符合前端 CUAAction 类型）
        if self.x is not None:
            result["x"] = self.x
        if self.y is not None:
            result["y"] = self.y

        # 同时保留 coordinate 数组（兼容执行层）
        if self.x is not None and self.y is not None:
            result["coordinate"] = [self.x, self.y]
            # 添加坐标系信息，执行层根据此字段判断是否需要转换
            result["coordinate_system"] = self.coordinate_system.value

        if self.text:
            result["text"] = self.text
        if self.key:
            result["key"] = self.key
        if self.keys:
            result["keys"] = self.keys
        if self.button:
            result["button"] = self.button
        if self.scroll_x or self.scroll_y:
            result["scroll"] = [self.scroll_x, self.scroll_y]
            result["scroll_x"] = self.scroll_x
            result["scroll_y"] = self.scroll_y
        if self.duration_ms:
            result["duration_ms"] = self.duration_ms

        # drag 扩展字段
        if self.end_x is not None:
            result["end_x"] = self.end_x
        if self.end_y is not None:
            result["end_y"] = self.end_y
        if self.path:
            result["path"] = self.path
        if self.speed is not None:
            result["speed"] = self.speed

        return result

    @classmethod
    def from_dict(cls, d: Dict[str, Any], coord_sys: CoordinateSystem = CoordinateSystem.NORMALIZED_1000) -> "DeviceAction":
        """
        从 LLM 输出的 action dict 构造 DeviceAction。

        处理 keys 字符串拆分、path 解析等。
        """
        raw_action_type = d.get("action_type", d.get("type", ""))
        action_type = parse_action_type(str(raw_action_type))
        if action_type is None:
            action_type = ActionType.STOP

        # 解析 keys 字段 (hotkey)
        keys_raw = d.get("keys")
        keys = None
        if keys_raw:
            if isinstance(keys_raw, list):
                keys = [str(k) for k in keys_raw]
            elif isinstance(keys_raw, str):
                keys = [k.strip() for k in keys_raw.split("+")]

        # 解析 path 字段 (drag polyline)
        path_raw = d.get("path")
        path = None
        if path_raw and isinstance(path_raw, list):
            path = path_raw

        return cls(
            action_type=action_type,
            x=d.get("x"),
            y=d.get("y"),
            text=d.get("text"),
            key=d.get("key"),
            keys=keys,
            button=d.get("button"),
            scroll_x=d.get("scroll_x", 0) or 0,
            scroll_y=d.get("scroll_y", 0) or 0,
            duration_ms=d.get("duration_ms", 0) or 0,
            end_x=d.get("end_x"),
            end_y=d.get("end_y"),
            path=path,
            speed=d.get("speed"),
            coordinate_system=coord_sys,
        )

    @classmethod
    def click(cls, x: int, y: int) -> "DeviceAction":
        return cls(action_type=ActionType.CLICK, x=x, y=y)

    @classmethod
    def right_click(cls, x: int, y: int) -> "DeviceAction":
        return cls(action_type=ActionType.RIGHT_CLICK, x=x, y=y)

    @classmethod
    def middle_click(cls, x: int, y: int) -> "DeviceAction":
        return cls(action_type=ActionType.MIDDLE_CLICK, x=x, y=y)

    @classmethod
    def double_click(cls, x: int, y: int, button: str = "left") -> "DeviceAction":
        return cls(action_type=ActionType.DOUBLE_CLICK, x=x, y=y, button=button)

    @classmethod
    def mouse_down(cls, button: str = "left", x: int = None, y: int = None) -> "DeviceAction":
        return cls(action_type=ActionType.MOUSE_DOWN, button=button, x=x, y=y)

    @classmethod
    def mouse_up(cls, button: str = "left", x: int = None, y: int = None) -> "DeviceAction":
        return cls(action_type=ActionType.MOUSE_UP, button=button, x=x, y=y)

    @classmethod
    def type_text(cls, text: str) -> "DeviceAction":
        return cls(action_type=ActionType.TYPE, text=text)

    @classmethod
    def press_key(cls, key: str) -> "DeviceAction":
        return cls(action_type=ActionType.KEY, key=key)

    @classmethod
    def hotkey(cls, keys: List[str]) -> "DeviceAction":
        return cls(action_type=ActionType.HOTKEY, keys=keys)

    @classmethod
    def key_down(cls, key: str) -> "DeviceAction":
        return cls(action_type=ActionType.KEY_DOWN, key=key)

    @classmethod
    def key_up(cls, key: str) -> "DeviceAction":
        return cls(action_type=ActionType.KEY_UP, key=key)

    @classmethod
    def scroll(cls, x: int, y: int, scroll_x: int = 0, scroll_y: int = -3) -> "DeviceAction":
        return cls(action_type=ActionType.SCROLL, x=x, y=y, scroll_x=scroll_x, scroll_y=scroll_y)

    @classmethod
    def drag_to(cls, x: int, y: int, end_x: int, end_y: int, speed: int = None) -> "DeviceAction":
        return cls(action_type=ActionType.DRAG, x=x, y=y, end_x=end_x, end_y=end_y, speed=speed)

    @classmethod
    def drag_path(cls, path: List[List[int]], speed: int = None) -> "DeviceAction":
        return cls(action_type=ActionType.DRAG, path=path, speed=speed)

    @classmethod
    def stop(cls) -> "DeviceAction":
        return cls(action_type=ActionType.STOP)


@dataclass
class PlannerOutput:
    """
    Planner 的输出 - 高层次的动作规划

    Planner 负责"想"，决定下一步做什么（自然语言描述）。
    """
    observation: str  # 对当前截图的观察
    reasoning: str  # 推理过程
    next_action: str  # 下一步动作的自然语言描述
    current_step: int = 1  # 当前步骤编号
    step_explanation: str = ""  # 当前步骤的解释
    expectation: str = ""  # 预期结果
    is_milestone_completed: bool = False  # 当前里程碑是否完成
    completion_summary: Optional[str] = None  # 完成时的摘要
    output_filename: Optional[str] = None  # 输出文件名 (如 "report.md")
    result_markdown: Optional[str] = None  # AI 主动生成的 markdown 文件内容
    step_memory: Optional[str] = None  # AI 的"小本本"：这一步记录的关键信息/笔记

    def to_dict(self) -> Dict[str, Any]:
        return {
            "Observation": self.observation,
            "Reasoning": self.reasoning,
            "Action": self.next_action,
            "Current Step": self.current_step,
            "Current Step Reason": self.step_explanation,
            "Expectation": self.expectation,
            "MilestoneCompleted": self.is_milestone_completed,
            "node_completion_summary": self.completion_summary,
            "output_filename": self.output_filename,
            "result_markdown": self.result_markdown,
            "step_memory": self.step_memory,
        }


@dataclass
class AgentStep:
    """
    Agent 单步执行的完整结果

    包含 Planner 的规划和 Actor 的执行结果。
    """
    planner_output: PlannerOutput
    device_actions: List[DeviceAction] = field(default_factory=list)
    reasoning_text: str = ""  # Actor 的推理文本
    token_usage: Dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None

    @property
    def device_action(self) -> Optional[DeviceAction]:
        """返回第一个 action（下游兼容便捷方法）"""
        return self.device_actions[0] if self.device_actions else None

    @property
    def is_completed(self) -> bool:
        """任务是否完成"""
        return self.planner_output.is_milestone_completed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "planner": self.planner_output.to_dict(),
            "actions": [a.to_dict() for a in self.device_actions],
            "reasoning": self.reasoning_text,
            "token_usage": self.token_usage,
            "is_completed": self.is_completed,
            "error": self.error,
        }


@dataclass
class NodeContext:
    """
    节点上下文 - Handler 传递给 Agent 的所有必要信息
    """
    node_id: str
    task_description: str  # 整体任务描述
    milestone_objective: str  # 当前里程碑目标
    guidance_steps: List[str] = field(default_factory=list)  # 指导步骤
    history_md: str = ""  # 历史动作的 Markdown（包含 working_memory）
    loop_context: Optional[Dict[str, Any]] = None  # 循环上下文（如果在循环中）
    knowledge_context: str = ""  # 外部知识上下文
    attached_files_content: str = ""  # 附件文件内容（已格式化）


@dataclass
class TokenUsage:
    """Token 使用统计"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost: float = 0.0
    model: str = ""

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
            cost=self.cost + other.cost,
            model=self.model or other.model,
        )


# ==================== 流式事件类型 ====================

# 不使用 dataclass 继承，直接定义独立的事件类，避免字段顺序问题

@dataclass
class ReasoningDeltaEvent:
    """推理过程的增量输出"""
    content: str
    source: str = "planner"  # "planner" or "actor"
    event_type: str = "reasoning_delta"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "content": self.content,
            "source": self.source,
        }


@dataclass
class PlanCompleteEvent:
    """Planner 规划完成事件"""
    planner_output: PlannerOutput
    event_type: str = "plan_complete"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "content": self.planner_output.to_dict(),
        }


@dataclass
class ActionEvent:
    """Actor 生成动作事件 — 始终包含 actions 列表"""
    actions: List[DeviceAction]
    event_type: str = "action"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "actions": [a.to_dict() for a in self.actions],
        }


@dataclass
class StepCompleteEvent:
    """单步执行完成事件"""
    step: AgentStep
    event_type: str = "step_complete"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "content": self.step.to_dict(),
        }


@dataclass
class ErrorEvent:
    """错误事件"""
    message: str
    event_type: str = "error"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "content": self.message,
        }


# ==================== Planner-Only 模式数据模型 ====================

@dataclass
class UnifiedPlannerOutput:
    """
    Unified Planner 的输出 - Planner-Only 模式

    一次 LLM 调用同时完成规划和动作生成：
    - 规划部分：observation, reasoning, next_action_description 等
    - 动作部分：actions 列表（始终是 list，单 action 也是长度为 1 的数组）
    """
    # === 规划部分 ===
    observation: str  # 对当前截图的观察
    reasoning: str  # 推理过程
    next_action_description: str  # 下一步动作的自然语言描述

    current_step: int = 1  # 当前步骤编号
    step_explanation: str = ""  # 当前步骤的解释
    expectation: str = ""  # 预期结果

    is_milestone_completed: bool = False  # 当前里程碑是否完成
    completion_summary: Optional[str] = None  # 完成时的摘要
    output_filename: Optional[str] = None  # 输出文件名
    result_markdown: Optional[str] = None  # AI 生成的 markdown 内容
    step_memory: Optional[str] = None  # 这一步记录的关键信息

    # === 动作部分 — 始终是 list ===
    actions: List[Dict[str, Any]] = field(default_factory=list)

    # === 元数据 ===
    coordinate_system: CoordinateSystem = CoordinateSystem.NORMALIZED_1000  # 默认千分位坐标

    def to_device_actions(self) -> List[DeviceAction]:
        """
        转换为 DeviceAction 列表。

        Returns:
            DeviceAction 对象列表
        """
        result = []
        for d in self.actions:
            result.append(DeviceAction.from_dict(d, coord_sys=self.coordinate_system))
        return result

    def to_device_action(self) -> Optional[DeviceAction]:
        """
        返回第一个 DeviceAction（便捷方法，下游兼容）。

        Returns:
            第一个 DeviceAction，如果 actions 为空则返回 None
        """
        actions = self.to_device_actions()
        return actions[0] if actions else None

    def to_planner_output(self) -> PlannerOutput:
        """
        转换为 PlannerOutput（兼容现有流程）

        Returns:
            PlannerOutput 对象
        """
        return PlannerOutput(
            observation=self.observation,
            reasoning=self.reasoning,
            next_action=self.next_action_description,
            current_step=self.current_step,
            step_explanation=self.step_explanation,
            expectation=self.expectation,
            is_milestone_completed=self.is_milestone_completed,
            completion_summary=self.completion_summary,
            output_filename=self.output_filename,
            result_markdown=self.result_markdown,
            step_memory=self.step_memory,
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            # 规划部分
            "Observation": self.observation,
            "Reasoning": self.reasoning,
            "Action": self.next_action_description,
            "Current Step": self.current_step,
            "Current Step Reason": self.step_explanation,
            "Expectation": self.expectation,
            "MilestoneCompleted": self.is_milestone_completed,
            "node_completion_summary": self.completion_summary,
            "output_filename": self.output_filename,
            "result_markdown": self.result_markdown,
            "step_memory": self.step_memory,
            # 动作部分 — 始终是 list
            "actions": self.actions,
            "coordinate_system": self.coordinate_system.value,
        }


@dataclass
class UnifiedCompleteEvent:
    """Unified Planner 规划完成事件"""
    unified_output: UnifiedPlannerOutput
    token_usage: Dict[str, int] = field(default_factory=dict)
    event_type: str = "unified_complete"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.event_type,
            "output": self.unified_output,
            "token_usage": self.token_usage,
        }
