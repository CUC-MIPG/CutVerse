"""
事件过滤器

负责过滤事件流，决定哪些事件发送给前端
"""

from typing import AsyncGenerator, Set
import logging

from .schemas import StandardEvent, InternalNodeEvent

logger = logging.getLogger(__name__)


class EventFilter:
    """
    事件过滤器

    根据事件类型决定是否发送给前端
    """

    # 前端可见的事件类型
    FRONTEND_VISIBLE_EVENTS: Set[str] = {
        "text",
        "client_request",
        "tool_call",         # 工具调用事件（GUI/Office 操作）
        "cua_start",
        "cua_delta",
        "cua_update",
        "cua_request",
        "cua_end",
        "error",
        "node_start",        # 节点开始事件（显示 Node 卡片）
        "node_end",          # 节点结束事件（更新 Node 卡片状态）
        "workflow_complete", # 工作流完成事件（注意：前端期望没有 d）
        "workflow_progress", # 工作流进度事件（节点切换通知）
    }

    # 仅后端可见的事件类型（以 "internal." 开头）
    BACKEND_ONLY_EVENTS: Set[str] = {
        "internal.planner_complete",
        "internal.actor_complete",
        "internal.flow_control_complete",
        "internal.functional_complete",
        "internal.mcp_complete",
        "internal.tool_complete",
    }

    @classmethod
    def should_send_to_frontend(cls, event: StandardEvent) -> bool:
        """
        判断事件是否应该发送给前端

        Args:
            event: 标准格式事件

        Returns:
            True表示应该发送给前端，False表示仅后端可见
        """
        event_type = event.type

        # 内部事件不发送给前端
        if event_type.startswith("internal."):
            return False

        # 检查是否在前端可见列表中
        return event_type in cls.FRONTEND_VISIBLE_EVENTS

    @classmethod
    async def filter_for_frontend(
        cls,
        event_stream: AsyncGenerator[StandardEvent, None]
    ) -> AsyncGenerator[StandardEvent, None]:
        """
        过滤事件流，只yield前端可见的事件

        Args:
            event_stream: 标准事件流

        Yields:
            前端可见的事件
        """
        async for event in event_stream:
            if cls.should_send_to_frontend(event):
                yield event
            else:
                # 后端事件仅记录日志
                logger.debug(f"Backend-only event: {event.type} (trace_id: {event.trace_id})")

    @classmethod
    async def filter_by_type(
        cls,
        event_stream: AsyncGenerator[StandardEvent, None],
        event_types: Set[str]
    ) -> AsyncGenerator[StandardEvent, None]:
        """
        按事件类型过滤

        Args:
            event_stream: 标准事件流
            event_types: 需要保留的事件类型集合

        Yields:
            匹配类型的事件
        """
        async for event in event_stream:
            if event.type in event_types:
                yield event

    @classmethod
    async def filter_by_cua_id(
        cls,
        event_stream: AsyncGenerator[StandardEvent, None],
        cua_id: str
    ) -> AsyncGenerator[StandardEvent, None]:
        """
        按CUA ID过滤（只保留特定CUA的事件）

        Args:
            event_stream: 标准事件流
            cua_id: CUA ID

        Yields:
            属于指定CUA的事件
        """
        async for event in event_stream:
            # 检查事件是否包含cuaId字段
            if hasattr(event, 'cuaId') and event.cuaId == cua_id:
                yield event
            # 非CUA事件也通过（如text, error等）
            elif not hasattr(event, 'cuaId'):
                yield event
