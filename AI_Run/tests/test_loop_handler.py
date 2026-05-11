"""
测试 Loop Node Handler V2

运行方式:
    cd /home/ec2-user/useit_agent
    python -m tests.test_loop_handler
"""

import asyncio
import json
from typing import Dict, Any
from unittest.mock import MagicMock, AsyncMock

# 添加项目路径
import sys
sys.path.insert(0, '/home/ec2-user/useit_agent')

from useit_ai_run.node_handler.logic_nodes.loop import (
    LoopNodeHandlerV2,
    LoopStartNodeHandlerV2,
    LoopEndNodeHandlerV2,
    LoopPlanner,
    LoopEndEvaluator,
    LoopContext,
)
from useit_ai_run.node_handler.base_v2 import NodeContext


def create_mock_flow_processor():
    """创建模拟的 FlowProcessor"""
    fp = MagicMock()
    fp.logger = MagicMock()
    fp.logger.logger = MagicMock()
    fp.workflow_id = "test_workflow"
    fp.node_states = {}
    
    # 模拟 graph_manager
    fp.graph_manager = MagicMock()
    fp.graph_manager.nodes = {
        "loop_1": {
            "id": "loop_1",
            "type": "loop",
            "data": {
                "title": "测试循环",
                "condition": "处理3个文件",
                "max_iteration": 5,
                "start_node_id": "loop_1start",
            }
        },
        "loop_1start": {
            "id": "loop_1start",
            "type": "loop-start",
            "parentId": "loop_1",
            "data": {"loop_id": "loop_1"}
        },
        "loop_1end": {
            "id": "loop_1end",
            "type": "loop-end",
            "parentId": "loop_1",
            "data": {}
        },
        "computer_use_1": {
            "id": "computer_use_1",
            "type": "computer-use",
            "parentId": "loop_1",
            "data": {"description": "打开文件并处理数据"}
        }
    }
    fp.graph_manager.edges = [
        {"source": "loop_1start", "target": "computer_use_1"},
        {"source": "computer_use_1", "target": "loop_1end"},
    ]
    fp.graph_manager.get_milestone_by_id = lambda x: fp.graph_manager.nodes.get(x)
    
    # 模拟 runtime_state
    fp.runtime_state = MagicMock()
    fp.runtime_state.record_node_action = MagicMock()
    fp.runtime_state.complete_node_action = MagicMock()
    
    return fp


def create_node_context(
    flow_processor,
    node_id: str,
    node_type: str,
    node_state: Dict[str, Any] = None,
) -> NodeContext:
    """创建 NodeContext"""
    node_dict = flow_processor.graph_manager.nodes.get(node_id, {})
    
    return NodeContext(
        flow_processor=flow_processor,
        node_id=node_id,
        node_dict=node_dict,
        node_state=node_state or {},
        node_type=node_type,
        screenshot_path="",
        query="测试任务：处理多个文件",
        history_md="",
        planner_model="gpt-4o-mini",
        planner_api_keys={"OPENAI_API_KEY": "test_key"},
        log_folder="./logs/test",
    )


async def test_loop_end_evaluator():
    """测试 LoopEndEvaluator"""
    print("\n" + "="*60)
    print("测试 LoopEndEvaluator")
    print("="*60)
    
    evaluator = LoopEndEvaluator()
    
    # 测试 1: 有迭代计划，还有剩余
    print("\n--- 测试 1: 有迭代计划，iteration=0, plan有3项 ---")
    decision = evaluator.evaluate(
        loop_id="loop_1",
        current_iteration=0,
        iteration_plan=["任务1", "任务2", "任务3"],
        max_iterations=5,
    )
    print(f"should_continue: {decision.should_continue}")
    print(f"observation: {decision.observation}")
    print(f"action: {decision.action}")
    assert decision.should_continue == True
    
    # 测试 2: 有迭代计划，已完成
    print("\n--- 测试 2: 有迭代计划，iteration=3, plan有3项 ---")
    decision = evaluator.evaluate(
        loop_id="loop_1",
        current_iteration=3,
        iteration_plan=["任务1", "任务2", "任务3"],
        max_iterations=5,
    )
    print(f"should_continue: {decision.should_continue}")
    print(f"observation: {decision.observation}")
    print(f"action: {decision.action}")
    assert decision.should_continue == False
    
    # 测试 3: 无迭代计划，按 max_iterations
    print("\n--- 测试 3: 无迭代计划，iteration=2, max=5 ---")
    decision = evaluator.evaluate(
        loop_id="loop_1",
        current_iteration=2,
        iteration_plan=[],
        max_iterations=5,
    )
    print(f"should_continue: {decision.should_continue}")
    print(f"observation: {decision.observation}")
    assert decision.should_continue == True
    
    # 测试 4: 无迭代计划，达到 max_iterations
    print("\n--- 测试 4: 无迭代计划，iteration=5, max=5 ---")
    decision = evaluator.evaluate(
        loop_id="loop_1",
        current_iteration=5,
        iteration_plan=[],
        max_iterations=5,
    )
    print(f"should_continue: {decision.should_continue}")
    print(f"observation: {decision.observation}")
    assert decision.should_continue == False
    
    print("\n✅ LoopEndEvaluator 测试通过!")


async def test_loop_start_handler():
    """测试 LoopStartNodeHandlerV2"""
    print("\n" + "="*60)
    print("测试 LoopStartNodeHandlerV2")
    print("="*60)
    
    fp = create_mock_flow_processor()
    
    # 设置循环状态
    fp.node_states["loop_1"] = {
        "iteration_plan": ["处理文件A", "处理文件B", "处理文件C"],
        "iteration": 0,
    }
    
    ctx = create_node_context(fp, "loop_1start", "loop-start")
    handler = LoopStartNodeHandlerV2()
    
    print("\n--- 执行 Loop Start Handler ---")
    events = []
    async for event in handler.execute(ctx):
        events.append(event)
        print(f"Event: {event.get('type')}")
        if event.get("type") == "loop_iteration":
            print(f"  iteration: {event.get('iteration')}/{event.get('total')}")
            print(f"  subtask: {event.get('subtask')}")
        elif event.get("type") == "node_complete":
            content = event.get("content", {})
            print(f"  summary: {content.get('node_completion_summary')}")
    
    assert len(events) == 2  # loop_iteration + node_complete
    assert events[0]["type"] == "loop_iteration"
    assert events[0]["iteration"] == 1
    assert events[0]["subtask"] == "处理文件A"
    
    print("\n✅ LoopStartNodeHandlerV2 测试通过!")


async def test_loop_end_handler():
    """测试 LoopEndNodeHandlerV2"""
    print("\n" + "="*60)
    print("测试 LoopEndNodeHandlerV2")
    print("="*60)
    
    fp = create_mock_flow_processor()
    
    # 设置循环状态 - 第一次迭代完成
    fp.node_states["loop_1"] = {
        "iteration_plan": ["处理文件A", "处理文件B", "处理文件C"],
        "iteration": 0,
    }
    
    ctx = create_node_context(fp, "loop_1end", "loop-end")
    handler = LoopEndNodeHandlerV2()
    
    print("\n--- 执行 Loop End Handler (iteration=0, 应继续) ---")
    events = []
    async for event in handler.execute(ctx):
        events.append(event)
        print(f"Event: {event.get('type')}")
        if event.get("type") == "node_complete":
            content = event.get("content", {})
            print(f"  break_loop: {content.get('break_loop')}")
            print(f"  summary: {content.get('node_completion_summary')}")
    
    assert events[-1]["content"]["break_loop"] == False
    
    # 测试最后一次迭代（iteration=3 表示已完成 3 次，plan 有 3 项，应结束）
    print("\n--- 执行 Loop End Handler (iteration=3, 应结束) ---")
    fp.node_states["loop_1"]["iteration"] = 3
    
    events = []
    async for event in handler.execute(ctx):
        events.append(event)
        print(f"Event: {event.get('type')}")
        if event.get("type") == "loop_complete":
            print(f"  total_iterations: {event.get('total_iterations')}")
        elif event.get("type") == "node_complete":
            content = event.get("content", {})
            print(f"  break_loop: {content.get('break_loop')}")
    
    assert events[-1]["content"]["break_loop"] == True
    
    print("\n✅ LoopEndNodeHandlerV2 测试通过!")


async def test_loop_context():
    """测试 LoopContext"""
    print("\n" + "="*60)
    print("测试 LoopContext")
    print("="*60)
    
    node_dict = {
        "id": "loop_1",
        "type": "loop",
        "data": {
            "title": "批量处理",
            "condition": "处理所有Excel文件",
            "max_iteration": 10,
        }
    }
    
    ctx = LoopContext.from_node_dict(
        node_dict=node_dict,
        node_state={"iteration": 2},
        loop_id="loop_1",
    )
    
    print(f"loop_id: {ctx.loop_id}")
    print(f"loop_goal: {ctx.loop_goal}")
    print(f"max_iterations: {ctx.max_iterations}")
    print(f"current_iteration: {ctx.current_iteration}")
    
    assert ctx.loop_id == "loop_1"
    assert ctx.loop_goal == "处理所有Excel文件"
    assert ctx.max_iterations == 10
    assert ctx.current_iteration == 2
    
    print("\n✅ LoopContext 测试通过!")


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("Loop Handler V2 测试套件")
    print("="*60)
    
    try:
        await test_loop_context()
        await test_loop_end_evaluator()
        await test_loop_start_handler()
        await test_loop_end_handler()
        
        print("\n" + "="*60)
        print("🎉 所有测试通过!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
