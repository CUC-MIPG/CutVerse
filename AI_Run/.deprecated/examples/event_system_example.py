"""
AI Run 事件系统示例

演示如何使用事件系统进行流式输出
"""

import asyncio
from typing import AsyncGenerator, Dict, Any
from useit_ai_run.events import (
    StreamEventManager,
    EventFilter,
    TextEvent,
    CUAStartEvent,
    CUADeltaEvent,
    CUAUpdateEvent,
    CUAEndEvent,
    ErrorEvent,
)


async def mock_raw_event_stream() -> AsyncGenerator[Dict[str, Any], None]:
    """
    模拟原始事件流（来自业务逻辑层）

    这模拟了 useit_loop_async_langchain 的输出
    """

    # 1. 文本说明
    yield {"type": "text", "delta": "好的，我来帮您操作 91 卫图助手。\n\n"}

    # 2. CUA 开始
    yield {
        "type": "cua_start",
        "cuaId": "cua_1",
        "step": 1,
        "title": "第 1 步：点击搜索框",
        "screenshotIndex": 0
    }

    # 3. Planner 思考过程（流式）
    yield {
        "type": "cua_delta",
        "cuaId": "cua_1",
        "reasoning": "我看到了 91 卫图助手的主界面。",
        "role": "planner"  # 注意：使用 "role" 而不是 "kind"（向后兼容）
    }

    await asyncio.sleep(0.5)  # 模拟思考延迟

    yield {
        "type": "cua_delta",
        "cuaId": "cua_1",
        "reasoning": "需要点击搜索框来输入地址...",
        "role": "planner"
    }

    # 4. Actor 生成动作
    yield {
        "type": "cua_delta",
        "cuaId": "cua_1",
        "reasoning": "准备点击坐标 (500, 100)...",
        "role": "actor"
    }

    yield {
        "type": "cua_update",
        "cuaId": "cua_1",
        "content": {
            "type": "click",
            "x": 500,
            "y": 100
        },
        "role": "actor"
    }

    # 5. CUA 结束
    yield {
        "type": "cua_end",
        "cuaId": "cua_1",
        "status": "completed",
        "title": "点击搜索框",
        "action": {"type": "click", "x": 500, "y": 100}
    }

    # 6. 内部事件（不会发送给前端）
    yield {
        "type": "node_complete",
        "content": {
            "node_id": "node_123",
            "node_type": "computer-use",
            "is_node_completed": False
        }
    }

    # 7. 最终说明
    yield {"type": "text", "delta": "\n\n✅ 操作完成！"}


async def example_basic_usage():
    """示例1：基本使用"""
    print("=" * 60)
    print("示例1：基本使用")
    print("=" * 60)

    # 创建事件管理器
    stream_manager = StreamEventManager(trace_id="example_trace_1")

    # 获取原始事件流
    raw_stream = mock_raw_event_stream()

    # 转换为标准事件
    standard_stream = stream_manager.stream_events(raw_stream)

    # 过滤前端可见事件
    frontend_stream = EventFilter.filter_for_frontend(standard_stream)

    # 输出事件
    async for event in frontend_stream:
        print(f"\n[{event.type}]")
        print(f"  {event.dict(exclude={'timestamp', 'trace_id'})}")

    # 输出统计信息
    print("\n" + "=" * 60)
    print("统计信息:")
    stats = stream_manager.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")


async def example_direct_event_creation():
    """示例2：直接创建标准事件（未来的目标）"""
    print("\n" + "=" * 60)
    print("示例2：直接创建标准事件")
    print("=" * 60)

    # 直接创建标准事件（不需要转换）
    events = [
        TextEvent(delta="开始处理...\n", trace_id="example_trace_2"),

        CUAStartEvent(
            cuaId="cua_2",
            step=1,
            title="示例步骤",
            screenshotIndex=0,
            trace_id="example_trace_2"
        ),

        CUADeltaEvent(
            cuaId="cua_2",
            reasoning="这是 Planner 的思考过程...",
            kind="planner",
            trace_id="example_trace_2"
        ),

        CUAUpdateEvent(
            cuaId="cua_2",
            content={"type": "click", "x": 100, "y": 200},
            kind="actor",
            trace_id="example_trace_2"
        ),

        CUAEndEvent(
            cuaId="cua_2",
            status="completed",
            title="完成",
            action={"type": "click", "x": 100, "y": 200},
            trace_id="example_trace_2"
        ),
    ]

    for event in events:
        print(f"\n[{event.type}]")
        print(f"  {event.dict(exclude={'timestamp', 'trace_id'})}")


async def example_error_handling():
    """示例3：错误处理"""
    print("\n" + "=" * 60)
    print("示例3：错误处理")
    print("=" * 60)

    async def error_stream():
        yield {"type": "text", "delta": "开始操作...\n"}

        # 模拟错误
        yield {
            "type": "error",
            "content": "操作失败：元素未找到",
            "error_code": "ELEMENT_NOT_FOUND",
            "details": {"selector": "#search-box"}
        }

    stream_manager = StreamEventManager(trace_id="example_trace_3")
    standard_stream = stream_manager.stream_events(error_stream())
    frontend_stream = EventFilter.filter_for_frontend(standard_stream)

    async for event in frontend_stream:
        print(f"\n[{event.type}]")
        if event.type == "error":
            print(f"  错误: {event.content}")
            print(f"  错误码: {event.error_code}")
            print(f"  详情: {event.details}")
        else:
            print(f"  {event.dict(exclude={'timestamp', 'trace_id'})}")


async def example_custom_filtering():
    """示例4：自定义过滤"""
    print("\n" + "=" * 60)
    print("示例4：自定义过滤 - 只保留 CUA 事件")
    print("=" * 60)

    stream_manager = StreamEventManager(trace_id="example_trace_4")
    standard_stream = stream_manager.stream_events(mock_raw_event_stream())

    # 只保留 CUA 相关事件
    cua_stream = EventFilter.filter_by_type(
        standard_stream,
        event_types={"cua_start", "cua_delta", "cua_update", "cua_end"}
    )

    async for event in cua_stream:
        print(f"\n[{event.type}] cuaId={event.cuaId}")


async def example_sse_format():
    """示例5：SSE 格式输出"""
    print("\n" + "=" * 60)
    print("示例5：SSE 格式输出")
    print("=" * 60)

    import json

    stream_manager = StreamEventManager(trace_id="example_trace_5")
    standard_stream = stream_manager.stream_events(mock_raw_event_stream())
    frontend_stream = EventFilter.filter_for_frontend(standard_stream)

    async for event in frontend_stream:
        # SSE 格式
        sse_line = f"data: {json.dumps(event.dict(), ensure_ascii=False)}\n\n"
        print(sse_line, end='')

    print("data: [DONE]\n")


async def main():
    """运行所有示例"""
    await example_basic_usage()
    await example_direct_event_creation()
    await example_error_handling()
    await example_custom_filtering()
    await example_sse_format()


if __name__ == "__main__":
    # 运行示例
    asyncio.run(main())
