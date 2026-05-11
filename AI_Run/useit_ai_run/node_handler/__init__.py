"""
`useit_ai_run.node_handler` package

This package provides node handlers for workflow execution.

Architecture:
- V1 (Legacy): BaseNodeHandler with sync/async handle() method
- V2 (New): BaseNodeHandlerV2 with unified async execute() interface

To keep backward compatibility while avoiding circular imports, we expose the
same symbols via lazy imports (PEP 562 `__getattr__`).

Note: MCP functionality has been deprecated.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # V1 Legacy handlers
    from .logic_nodes.base import BaseNodeHandler
    from .logic_nodes.start import StartNodeHandler
    from .logic_nodes.end import EndNodeHandler
    from .logic_nodes.if_else import IfElseNodeHandler
    from .logic_nodes.loop import LoopNodeHandler
    from .logic_nodes.loop_start import LoopStartNodeHandler
    from .logic_nodes.loop_end import LoopEndNodeHandler

    # DEPRECATED: MCP functionality
    # from .functional_nodes.mcp_node.mcp import MCPNodeHandler
    from .functional_nodes.human_in_the_loop.human_in_the_loop import HumanInTheLoopNodeHandler
    
    # V2 New architecture
    from .base_v2 import BaseNodeHandlerV2, NodeContext, SCREENSHOT_NOT_REQUIRED_TYPES
    from .registry import NodeHandlerRegistry

__all__ = [
    # V1 Legacy handlers
    "BaseNodeHandler",
    "StartNodeHandler",
    "EndNodeHandler",
    "LoopNodeHandler",
    "LoopStartNodeHandler",
    "LoopEndNodeHandler",
    "IfElseNodeHandler",
    # "MCPNodeHandler",  # DEPRECATED
    # "LLMNodeHandler",  # Not implemented
    "HumanInTheLoopNodeHandler",
    # "WebSearchNodeHandler",  # Not implemented
    # V2 New architecture
    "BaseNodeHandlerV2",
    "NodeContext",
    "NodeHandlerRegistry",
    "SCREENSHOT_NOT_REQUIRED_TYPES",
]


def __getattr__(name: str) -> Any:
    # ==================== V1 Legacy handlers ====================
    if name == "BaseNodeHandler":
        from .logic_nodes.base import BaseNodeHandler as _T
        return _T
    if name == "StartNodeHandler":
        from .logic_nodes.start import StartNodeHandler as _T
        return _T
    if name == "EndNodeHandler":
        from .logic_nodes.end import EndNodeHandler as _T
        return _T
    if name == "IfElseNodeHandler":
        from .logic_nodes.if_else import IfElseNodeHandler as _T
        return _T
    if name == "LoopNodeHandler":
        from .logic_nodes.loop import LoopNodeHandler as _T
        return _T
    if name == "LoopStartNodeHandler":
        from .logic_nodes.loop_start import LoopStartNodeHandler as _T
        return _T
    if name == "LoopEndNodeHandler":
        from .logic_nodes.loop_end import LoopEndNodeHandler as _T
        return _T
    # DEPRECATED: MCP functionality
    # if name == "MCPNodeHandler":
    #     from .functional_nodes.mcp_node.mcp import MCPNodeHandler as _T
    #     return _T
    if name == "HumanInTheLoopNodeHandler":
        from .functional_nodes.human_in_the_loop.human_in_the_loop import HumanInTheLoopNodeHandler as _T
        return _T

    # ==================== V2 New architecture ====================
    if name == "BaseNodeHandlerV2":
        from .base_v2 import BaseNodeHandlerV2 as _T
        return _T
    if name == "NodeContext":
        from .base_v2 import NodeContext as _T
        return _T
    if name == "NodeHandlerRegistry":
        from .registry import NodeHandlerRegistry as _T
        return _T
    if name == "SCREENSHOT_NOT_REQUIRED_TYPES":
        from .base_v2 import SCREENSHOT_NOT_REQUIRED_TYPES as _T
        return _T

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
