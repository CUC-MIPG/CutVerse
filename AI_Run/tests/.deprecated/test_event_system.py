"""
测试事件系统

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
    """模拟原始事件流（来自 useit_loop_async_langchain）"""

    # 1. 配置信息（内部事件）
    yield {"type": "config_info", "content": {"planner_model": "gpt-4o-mini"}}

    # 2. 状态事件（内部事件）
    yield {"type": "status", "content": "Starting processing"}

    # 3. CUA 开始（前端可见）
    yield {
        "type": "cua_start",
        "cuaId": "cua_1",
        "step": 1,
        "title": "第1步",
        "screenshotIndex": 0
    }

    # 4. Planner 思考（前端可见）
    yield {
        "type": "cua_delta",
        "cuaId": "cua_1",
        "reasoning": "分析界面...",
        "role": "planner"  # 注意：使用 "role" 而不是 "kind"
    }

    # 5. Actor 动作（前端可见）
    yield {
        "type": "cua_update",
        "cuaId": "cua_1",
        "content": {"type": "click", "x": 100, "y": 200},
        "role": "actor"
    }

    # 6. CUA 结束（前端可见）
    yield {
        "type": "cua_end",
        "cuaId": "cua_1",
        "status": "completed",
        "action": {"type": "click", "x": 100, "y": 200}
    }

    # 7. 节点完成（内部事件）
    yield {
        "type": "node_complete",
        "content": {
            "node_id": "node_123",
            "node_type": "computer-use",
            "is_node_completed": True
        }
    }

    # 8. 最终结果（内部事件）
    yield {
        "type": "final_result",
        "content": {"status": "success"}
    }

    # 9. 完成标记（内部事件）
    yield {"type": "done"}


async def test_event_conversion():
    """测试事件转换"""
    print("\n" + "="*60)
    print("测试1: 事件转换")
    print("="*60)

    # 测试前端可见事件
    cua_start = {"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "测试"}
    converted = EventAdapter.convert(cua_start, trace_id="test_trace")

    assert isinstance(converted, CUAStartEvent), "转换类型错误"
    assert converted.cuaId == "cua_1", "字段值错误"
    assert converted.trace_id == "test_trace", "trace_id未设置"
    print("✅ CUA Start 事件转换成功")

    # 测试内部事件
    config_info = {"type": "config_info", "content": {"model": "gpt-4"}}
    converted = EventAdapter.convert(config_info, trace_id="test_trace")

    assert isinstance(converted, InternalNodeEvent), "转换类型错误"
    assert converted.type == "internal.config_info", "内部事件类型错误"
    print("✅ Config Info 内部事件转换成功")


async def test_event_filtering():
    """测试事件过滤"""
    print("\n" + "="*60)
    print("测试2: 事件过滤")
    print("="*60)

    # 创建各种事件
    frontend_events = [
        TextEvent(delta="测试文本"),
        CUAStartEvent(cuaId="cua_1", step=1, title="测试"),
        CUADeltaEvent(cuaId="cua_1", reasoning="思考...", kind="planner"),
        ErrorEvent(content="测试错误"),
    ]

    internal_events = [
        InternalNodeEvent(type="internal.config_info", metadata={}),
        InternalNodeEvent(type="internal.node_complete", node_id="node_1"),
    ]

    # 测试前端可见事件
    for event in frontend_events:
        assert EventFilter.should_send_to_frontend(event), f"{event.type} 应该对前端可见"
    print(f"✅ {len(frontend_events)} 个前端可见事件验证通过")

    # 测试内部事件
    for event in internal_events:
        assert not EventFilter.should_send_to_frontend(event), f"{event.type} 不应该对前端可见"
    print(f"✅ {len(internal_events)} 个内部事件验证通过")


async def test_stream_manager():
    """测试流式管理器"""
    print("\n" + "="*60)
    print("测试3: 流式管理器")
    print("="*60)

    # 创建管理器
    manager = StreamEventManager(trace_id="test_stream")

    # 获取原始事件流
    raw_stream = mock_raw_event_stream()

    # 转换为标准事件
    standard_stream = manager.stream_events(raw_stream)

    # 收集事件
    all_events = []
    frontend_events = []
    internal_events = []

    async for event in standard_stream:
        all_events.append(event)

        if EventFilter.should_send_to_frontend(event):
            frontend_events.append(event)
        else:
            internal_events.append(event)

    # 验证结果
    print(f"\n总事件数: {len(all_events)}")
    print(f"前端可见事件: {len(frontend_events)}")
    print(f"内部事件: {len(internal_events)}")

    # 详细显示
    print("\n前端可见事件类型:")
    for event in frontend_events:
        print(f"  - {event.type}")

    print("\n内部事件类型:")
    for event in internal_events:
        print(f"  - {event.type}")

    # 验证
    assert len(all_events) == 9, f"总事件数应为9，实际为{len(all_events)}"
    assert len(frontend_events) == 4, f"前端可见事件应为4，实际为{len(frontend_events)}"
    assert len(internal_events) == 5, f"内部事件应为5，实际为{len(internal_events)}"

    print("\n✅ 流式管理器测试通过")

    # 显示统计信息
    stats = manager.get_stats()
    print(f"\n统计信息:")
    print(f"  trace_id: {stats['trace_id']}")
    print(f"  总事件: {stats['total_events']}")
    print(f"  耗时: {stats['elapsed_time']:.3f}s")
    print(f"  事件类型分布: {stats['event_type_stats']}")


async def test_complete_flow():
    """测试完整流程"""
    print("\n" + "="*60)
    print("测试4: 完整事件流转")
    print("="*60)

    # 模拟 AI Run 服务
    print("\n[AI Run 服务] 生成事件...")
    manager = StreamEventManager(trace_id="complete_flow_test")
    raw_stream = mock_raw_event_stream()
    standard_stream = manager.stream_events(raw_stream)

    # 模拟 Engineering Agent 后端过滤
    print("[Engineering Agent] 过滤事件...")
    filtered_stream = EventFilter.filter_for_frontend(standard_stream)

    # 模拟前端接收
    print("[前端] 接收事件:\n")
    event_count = 0
    async for event in filtered_stream:
        event_count += 1
        event_dict = event.dict()
        print(f"  {event_count}. [{event_dict['type']}] {event_dict}")

    print(f"\n✅ 前端共接收 {event_count} 个事件")
    assert event_count == 4, f"前端应接收4个事件，实际为{event_count}"


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("AI Run 事件系统测试")
    print("="*60)

    try:
        await test_event_conversion()
        await test_event_filtering()
        await test_stream_manager()
        await test_complete_flow()

        print("\n" + "="*60)
        print("✅ 所有测试通过！")
        print("="*60)

    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
        raise
    except Exception as e:
        print(f"\n❌ 测试错误: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
