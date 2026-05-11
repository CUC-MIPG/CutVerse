"""
测试事件系统 - 简化版（无emoji）

验证事件转换、过滤和流转是否正常工作
"""

import asyncio
import sys
import os

# 添加路径以便导入模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from useit_ai_run.events import (
    StreamEventManager,
    EventFilter,
    EventAdapter,
    TextEvent,
    CUAStartEvent,
    CUADeltaEvent,
    CUAUpdateEvent,
    CUAEndEvent,
    ErrorEvent,
    InternalNodeEvent,
)


async def mock_raw_event_stream():
    """模拟原始事件流"""
    yield {"type": "config_info", "content": {"planner_model": "gpt-4o-mini"}}
    yield {"type": "status", "content": "Starting processing"}
    yield {"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "Step 1", "screenshotIndex": 0}
    yield {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "Analyzing...", "role": "planner"}
    yield {"type": "cua_update", "cuaId": "cua_1", "content": {"type": "click", "x": 100, "y": 200}, "role": "actor"}
    yield {"type": "cua_end", "cuaId": "cua_1", "status": "completed", "action": {"type": "click"}}
    yield {"type": "node_complete", "content": {"node_id": "node_123", "node_type": "computer-use"}}
    yield {"type": "final_result", "content": {"status": "success"}}
    yield {"type": "done"}


async def test_basic():
    """基础测试"""
    print("\n" + "="*60)
    print("Test 1: Event Conversion and Filtering")
    print("="*60)

    manager = StreamEventManager(trace_id="test_basic")
    raw_stream = mock_raw_event_stream()
    standard_stream = manager.stream_events(raw_stream)

    frontend_events = []
    internal_events = []

    async for event in standard_stream:
        if EventFilter.should_send_to_frontend(event):
            frontend_events.append(event)
        else:
            internal_events.append(event)

    print(f"\nTotal events: {len(frontend_events) + len(internal_events)}")
    print(f"Frontend visible events: {len(frontend_events)}")
    print(f"Internal events: {len(internal_events)}")

    print("\nFrontend event types:")
    for event in frontend_events:
        print(f"  - {event.type}")

    print("\nInternal event types:")
    for event in internal_events:
        print(f"  - {event.type}")

    # Assertions
    assert len(frontend_events) == 4, f"Expected 4 frontend events, got {len(frontend_events)}"
    assert len(internal_events) == 5, f"Expected 5 internal events, got {len(internal_events)}"

    print("\n[PASS] Test 1 passed!")

    # Stats
    stats = manager.get_stats()
    print(f"\nStats:")
    print(f"  trace_id: {stats['trace_id']}")
    print(f"  total_events: {stats['total_events']}")
    print(f"  elapsed_time: {stats['elapsed_time']:.3f}s")


async def main():
    """运行测试"""
    print("\n" + "="*60)
    print("AI Run Event System Test")
    print("="*60)

    try:
        await test_basic()

        print("\n" + "="*60)
        print("[PASS] All tests passed!")
        print("="*60)

    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        raise
    except Exception as e:
        print(f"\n[ERROR] Test error: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
