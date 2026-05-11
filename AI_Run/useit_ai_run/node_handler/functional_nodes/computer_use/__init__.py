"""
Computer Use 节点处理器

支持的 action_type:
- gui: 通用 GUI 操作
- autocad: AutoCAD 专用操作
- excel: Excel 专用操作
- word: Word 专用操作
"""

from .action_type_dispatcher import (
    ActionType,
    ActionTypeDispatcher,
    get_action_type_from_node,
    get_model_from_node,
    get_dispatcher,
    dispatch_by_action_type,
)

__all__ = [
    "ActionType",
    "ActionTypeDispatcher", 
    "get_action_type_from_node",
    "get_model_from_node",
    "get_dispatcher",
    "dispatch_by_action_type",
]

