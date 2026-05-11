"""
AI Run 统一事件系统

提供统一的事件格式、事件转换、事件过滤和事件流管理功能。

使用示例:
    from useit_ai_run.events import StreamEventManager, EventFilter

    async def generate_events():
        manager = StreamEventManager()
        raw_stream = useit_loop_async_langchain(...)
        standard_stream = manager.stream_events(raw_stream)
        filtered_stream = EventFilter.filter_for_frontend(standard_stream)

        async for event in filtered_stream:
            yield event.dict()
"""

from .schemas import (
    BaseStreamEvent,
    TextEvent,
    ClientRequestEvent,
    CUAStartEvent,
    CUADeltaEvent,
    CUAUpdateEvent,
    CUARequestEvent,
    CUAEndEvent,
    ErrorEvent,
    WorkflowCompleteEvent,
    NodeStartEvent,
    NodeEndEvent,
    InternalNodeEvent,
)

from .adapter import EventAdapter
from .manager import StreamEventManager
from .filter import EventFilter

__all__ = [
    # Schemas
    "BaseStreamEvent",
    "TextEvent",
    "ClientRequestEvent",
    "CUAStartEvent",
    "CUADeltaEvent",
    "CUAUpdateEvent",
    "CUARequestEvent",
    "CUAEndEvent",
    "ErrorEvent",
    "WorkflowCompleteEvent",
    "NodeStartEvent",
    "NodeEndEvent",
    "InternalNodeEvent",
    # Core components
    "EventAdapter",
    "StreamEventManager",
    "EventFilter",
]
