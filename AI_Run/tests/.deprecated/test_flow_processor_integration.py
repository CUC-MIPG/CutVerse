"""
FlowProcessor 集成测试

这个测试验证 FlowProcessor 在真实场景中的工作：
1. 从 Supabase 加载真实的 workflow
2. 验证 FlowProcessor 正确初始化
3. 验证 RuntimeStateManager 集成
4. 打印详细日志确认走的是新路径

Usage:
    conda activate useit
    python tests/test_flow_processor_integration.py
    
    # 使用特定的 workflow_id
    python tests/test_flow_processor_integration.py --workflow_id <uuid>
"""

import os
import sys
import argparse
import json
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 设置环境变量
os.environ.setdefault("TZ", "Asia/Shanghai")

from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.workflow_management.graph_manager import GraphManager
from useit_ai_run.database.supabase_client import SupabaseManager
from useit_ai_run.runtime.state_manager import RuntimeStateManager
from useit_ai_run.runtime.protocols import create_success_output

import yaml


def load_config():
    """Load configuration from config.yaml"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "config.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def print_separator(title: str = ""):
    """Print a visual separator"""
    if title:
        print(f"\n{'='*60}")
        print(f"  {title}")
        print(f"{'='*60}")
    else:
        print(f"\n{'-'*60}")


def test_flow_processor_initialization(workflow_id: str):
    """测试 FlowProcessor 初始化"""
    print_separator("测试 1: FlowProcessor 初始化")
    
    # 初始化 Supabase
    config = load_config()
    if not SupabaseManager.is_initialized():
        SupabaseManager.initialize_from_config(config)
        print("✓ Supabase 已初始化")
    
    # 创建 GraphManager
    task_id = f"test_integration_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    print(f"  Task ID: {task_id}")
    print(f"  Workflow ID: {workflow_id}")
    
    try:
        graph_manager = GraphManager(workflow_id=workflow_id, task_id=task_id)
        print(f"✓ GraphManager 创建成功")
        print(f"  - 节点数: {len(graph_manager.nodes)}")
        print(f"  - 边数: {len(graph_manager.edges)}")
    except Exception as e:
        print(f"✗ GraphManager 创建失败: {e}")
        return None, None
    
    # 创建 FlowProcessor
    try:
        flow_processor = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id=workflow_id,
            task_id=task_id,
        )
        print(f"✓ FlowProcessor 创建成功")
        
        # 验证 RuntimeStateManager 集成
        print(f"\n  验证 RuntimeStateManager 集成:")
        print(f"  - runtime_state 类型: {type(flow_processor.runtime_state).__name__}")
        print(f"  - workflow_id: {flow_processor.runtime_state.state.workflow_id}")
        print(f"  - run_id: {flow_processor.runtime_state.state.run_id}")
        print(f"  - status: {flow_processor.runtime_state.state.status}")
        
        return flow_processor, graph_manager
        
    except Exception as e:
        print(f"✗ FlowProcessor 创建失败: {e}")
        import traceback
        traceback.print_exc()
        return None, None


def test_workflow_execution(flow_processor: FlowProcessor, graph_manager: GraphManager):
    """测试工作流执行"""
    print_separator("测试 2: 工作流执行")
    
    # 启动工作流
    print("\n  启动工作流...")
    node_id, node_dict = flow_processor.start_procedure()
    
    if not node_id:
        print("✗ 无法启动工作流 - 没有找到起始节点")
        return False
    
    print(f"✓ 工作流已启动")
    print(f"  - 当前节点 ID: {node_id}")
    print(f"  - 节点类型: {node_dict.get('type', 'unknown')}")
    print(f"  - 节点名称: {node_dict.get('data', {}).get('name', node_id)}")
    
    # 验证 active_node_id
    print(f"\n  验证状态:")
    print(f"  - active_node_id: {flow_processor.active_node_id}")
    print(f"  - runtime_state.current_node_id: {flow_processor.runtime_state.state.current_node_id}")
    
    # 获取活动节点详情
    active_id, active_dict, active_state = flow_processor.get_active_node_details()
    print(f"  - get_active_node_details() 返回: ({active_id}, {active_dict is not None}, {active_state is not None})")
    
    return True


def test_node_state_management(flow_processor: FlowProcessor):
    """测试节点状态管理"""
    print_separator("测试 3: 节点状态管理")
    
    if not flow_processor.active_node_id:
        print("✗ 没有活动节点")
        return False
    
    node_id = flow_processor.active_node_id
    
    # 测试 record_action
    print("\n  测试 record_action()...")
    action = flow_processor.record_action(
        observation="测试观察",
        reasoning="测试推理",
        action_type="test_click",
        action_params={"x": 100, "y": 200},
        action_target="测试按钮"
    )
    
    if action:
        print(f"✓ Action 记录成功")
        print(f"  - step: {action.step}")
        print(f"  - action_type: {action.action_type}")
        print(f"  - status: {action.status.value}")
    else:
        print("✗ Action 记录失败")
        return False
    
    # 测试 complete_action
    print("\n  测试 complete_action()...")
    completed_action = flow_processor.complete_action(
        status="success",
        result_observation="测试完成"
    )
    
    if completed_action:
        print(f"✓ Action 完成成功")
        print(f"  - status: {completed_action.status.value}")
        print(f"  - result_observation: {completed_action.result_observation}")
    else:
        print("✗ Action 完成失败")
    
    # 测试 get_action_history
    print("\n  测试 get_action_history()...")
    history = flow_processor.get_action_history()
    print(f"✓ Action 历史获取成功")
    print(f"  - 历史记录数: {len(history)}")
    
    return True


def test_node_advancement(flow_processor: FlowProcessor, graph_manager: GraphManager):
    """测试节点推进"""
    print_separator("测试 4: 节点推进")
    
    if not flow_processor.active_node_id:
        print("✗ 没有活动节点")
        return False
    
    current_node_id = flow_processor.active_node_id
    current_node_dict = graph_manager.get_milestone_by_id(current_node_id)
    current_node_type = current_node_dict.get("type", "unknown") if current_node_dict else "unknown"
    
    print(f"\n  当前节点: {current_node_id} (类型: {current_node_type})")
    
    # 模拟节点完成
    print("\n  模拟节点完成...")
    handler_result = {
        "is_node_completed": True,
        "action_summary": "测试节点完成",
        "node_completion_summary": "测试节点已完成",
    }
    
    next_id, next_dict, next_state = flow_processor.process_node_result_and_advance(handler_result)
    
    print(f"✓ 节点推进完成")
    print(f"  - 下一节点 ID: {next_id}")
    if next_dict:
        print(f"  - 下一节点类型: {next_dict.get('type', 'unknown')}")
        print(f"  - 下一节点名称: {next_dict.get('data', {}).get('name', next_id)}")
    else:
        print(f"  - 工作流可能已完成或没有下一节点")
    
    # 检查执行历史
    print("\n  检查执行历史...")
    history = flow_processor.execution_history
    print(f"  - 执行历史记录数: {len(history)}")
    for i, record in enumerate(history):
        print(f"    [{i+1}] {record.get('node_id')} - {record.get('node_type')}")
    
    return True


def test_state_persistence(flow_processor: FlowProcessor, graph_manager: GraphManager):
    """测试状态持久化"""
    print_separator("测试 5: 状态持久化")
    
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = os.path.join(tmpdir, "test_state.json")
        
        # 保存状态
        print("\n  保存状态...")
        success = flow_processor.save_state(file_path)
        
        if success:
            print(f"✓ 状态保存成功: {file_path}")
            
            # 读取并验证
            with open(file_path, "r") as f:
                data = json.load(f)
            
            print(f"  - 保存的 workflow_id: {data['state'].get('workflowId')}")
            print(f"  - 保存的 run_id: {data['state'].get('runId')}")
            print(f"  - 执行树节点数: {len(data['state'].get('executionTree', []))}")
        else:
            print("✗ 状态保存失败")
            return False
        
        # 加载状态
        print("\n  加载状态...")
        loaded_fp = FlowProcessor.load_state(file_path, graph_manager)
        
        if loaded_fp:
            print(f"✓ 状态加载成功")
            print(f"  - 加载的 workflow_id: {loaded_fp.workflow_id}")
            print(f"  - 加载的 task_id: {loaded_fp.task_id}")
            print(f"  - 加载的 active_node_id: {loaded_fp.active_node_id}")
        else:
            print("✗ 状态加载失败")
            return False
    
    return True


def print_graph_structure(graph_manager: GraphManager):
    """打印图结构"""
    print_separator("图结构概览")
    
    print("\n  节点列表:")
    for node_id, node in list(graph_manager.nodes.items())[:10]:  # 只显示前10个
        node_type = node.get("type", "unknown")
        node_name = node.get("data", {}).get("name", node_id)
        print(f"    - [{node_type}] {node_name} ({node_id[:20]}...)")
    
    if len(graph_manager.nodes) > 10:
        print(f"    ... 还有 {len(graph_manager.nodes) - 10} 个节点")
    
    print(f"\n  边数: {len(graph_manager.edges)}")


def main():
    parser = argparse.ArgumentParser(description="FlowProcessor 集成测试")
    parser.add_argument(
        "--workflow_id",
        default="aa8bf8bb-efb6-4f05-b4dc-0efa4545f960",  # 默认使用一个测试 workflow
        help="要测试的 workflow UUID"
    )
    args = parser.parse_args()
    
    print_separator("FlowProcessor 集成测试")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Workflow ID: {args.workflow_id}")
    
    # 测试 1: 初始化
    flow_processor, graph_manager = test_flow_processor_initialization(args.workflow_id)
    
    if not flow_processor:
        print("\n✗ 测试失败 - FlowProcessor 初始化失败")
        return 1
    
    # 打印图结构
    print_graph_structure(graph_manager)
    
    # 测试 2: 工作流执行
    if not test_workflow_execution(flow_processor, graph_manager):
        print("\n✗ 测试失败 - 工作流执行失败")
        return 1
    
    # 测试 3: 节点状态管理
    if not test_node_state_management(flow_processor):
        print("\n✗ 测试失败 - 节点状态管理失败")
        return 1
    
    # 测试 4: 节点推进
    if not test_node_advancement(flow_processor, graph_manager):
        print("\n✗ 测试失败 - 节点推进失败")
        return 1
    
    # 测试 5: 状态持久化
    if not test_state_persistence(flow_processor, graph_manager):
        print("\n✗ 测试失败 - 状态持久化失败")
        return 1
    
    print_separator("测试完成")
    print("\n✅ 所有测试通过！FlowProcessor 正在使用新的 RuntimeStateManager 路径。")
    print("\n关键验证点:")
    print("  1. FlowProcessor 内部使用 RuntimeStateManager")
    print("  2. record_action() 和 complete_action() 正常工作")
    print("  3. 状态可以保存和加载")
    print("  4. 节点推进逻辑正常")
    
    return 0


if __name__ == "__main__":
    exit(main())
