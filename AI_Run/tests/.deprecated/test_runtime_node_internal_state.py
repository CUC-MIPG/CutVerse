"""
Test Node Internal State Management

Tests the new node internal state features:
- ActionRecord and action_history
- internal_state key-value store
- Retry and failure tracking
- AI Markdown display of actions
"""

import os
import sys
import json
import yaml
import time
from typing import Dict, Any, Optional, List

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from useit_ai_run.database.supabase_client import SupabaseManager
from useit_ai_run.workflow_management.graph_manager import GraphManager
from useit_ai_run.runtime import (
    RuntimeStateManager,
    AIMarkdownTransformer,
    FrontendTransformer,
    NodeStatus,
    ActionRecord,
    ActionStatus,
)
from useit_ai_run.runtime.protocols import create_success_output


# Test configuration
WORKFLOW_UUID = "bd41feef-4a35-406d-b219-40d7216ce735"
OUTPUT_DIR = "tests/output/runtime_node_internal_state_test"


def load_config() -> dict:
    """Load configuration from config.yaml"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "config.yaml")
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def ensure_output_dir():
    """Ensure output directory exists"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"✓ Output directory: {OUTPUT_DIR}")


def save_to_file(filename: str, content: str, is_json: bool = False):
    """Save content to file"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        if is_json:
            json.dump(content, f, indent=2, ensure_ascii=False)
        else:
            f.write(content)
    print(f"  → Saved: {filepath}")


def main():
    """Main test function"""
    print("=" * 70)
    print("Node Internal State Management 测试")
    print(f"Workflow UUID: {WORKFLOW_UUID}")
    print("=" * 70)
    
    # Setup
    ensure_output_dir()
    
    # Load config and initialize Supabase
    config = load_config()
    if not SupabaseManager.is_initialized():
        SupabaseManager.initialize_from_config(config)
    
    # Download graph
    print("\n【步骤 1】下载 Graph")
    graph_manager = GraphManager(workflow_id=WORKFLOW_UUID, task_id="test_internal_state")
    print(f"✓ 节点数: {len(graph_manager.nodes)}, 边数: {len(graph_manager.edges)}")
    
    # Create runtime
    runtime = RuntimeStateManager(
        workflow_id=WORKFLOW_UUID,
        run_id=f"test_run_{int(time.time())}",
        initial_variables={"user": "test_user"}
    )
    
    markdown_snapshots = []
    stage_counter = [0]
    
    def capture_markdown(stage_name: str):
        """Capture markdown at current stage"""
        stage_counter[0] += 1
        md = AIMarkdownTransformer(
            runtime.state,
            graph_nodes=graph_manager.nodes,
            graph_edges=graph_manager.edges,
        ).transform()
        markdown_snapshots.append({
            "stage": stage_counter[0],
            "name": stage_name,
            "markdown": md,
        })
        print(f"\n  📸 阶段 {stage_counter[0]}: {stage_name}")
        print("-" * 50)
        print(md)
        print("-" * 50)
    
    def get_node_info(node_id: str) -> Dict[str, Any]:
        node = graph_manager.nodes.get(node_id, {})
        data = node.get("data", {})
        return {
            "id": node_id,
            "type": data.get("type", "unknown"),
            "title": data.get("title", node_id),
            "instruction": data.get("instruction", ""),
            "parent": node.get("parentNode"),
        }
    
    print("\n【步骤 2】执行工作流 - 测试 Node 内部状态")
    
    # Find and execute start node
    start_node_id = graph_manager._find_start_node_id()
    start_info = get_node_info(start_node_id)
    
    runtime.start_node(start_node_id, start_info["title"], start_info["type"])
    runtime.complete_node(
        start_node_id,
        create_success_output(start_node_id, history_summary="工作流启动")
    )
    print(f"\n✓ Start 节点完成")
    
    # Get loop node
    edges = graph_manager.adjacency_list.get(start_node_id, [])
    loop_id = edges[0]["target"] if edges else None
    loop_info = get_node_info(loop_id)
    
    # Start loop
    runtime.start_node(loop_id, loop_info["title"], loop_info["type"])
    runtime.start_loop_iteration(loop_id)
    
    # Find loop-start
    loop_start_id = None
    for nid, n in graph_manager.nodes.items():
        if n.get("parentNode") == loop_id and n.get("data", {}).get("type") == "loop-start":
            loop_start_id = nid
            break
    
    # Execute loop-start
    loop_start_info = get_node_info(loop_start_id)
    runtime.start_node(loop_start_id, loop_start_info["title"], loop_start_info["type"], parent_id=loop_id)
    runtime.complete_node(
        f"{loop_start_id}_iter_1",
        create_success_output(f"{loop_start_id}_iter_1", history_summary="迭代开始")
    )
    
    # Get first computer-use node
    edges = graph_manager.adjacency_list.get(loop_start_id, [])
    cu_node_id = edges[0]["target"] if edges else None
    cu_info = get_node_info(cu_node_id)
    
    print(f"\n{'='*50}")
    print(f"测试 Computer Use 节点: {cu_info['title']}")
    print(f"Instruction: {cu_info['instruction']}")
    print(f"{'='*50}")
    
    # Start computer-use node
    cu_node = runtime.start_node(
        cu_node_id,
        cu_info["title"],
        cu_info["type"],
        parent_id=loop_id,
        input_data={"instruction": cu_info["instruction"]}
    )
    cu_runtime_id = cu_node.id
    
    capture_markdown("Computer Use 节点开始")
    
    # ========== 模拟 Agent 执行多个 Action ==========
    
    print("\n【模拟 Agent 执行】")
    
    # Action 1: 观察屏幕
    print("\n  Action 1: 观察屏幕...")
    action1 = runtime.record_node_action(
        cu_runtime_id,
        observation="看到 SEP 系统登录页面",
        reasoning="需要点击登录按钮进入系统",
        action_type="click",
        action_target="登录按钮",
        action_params={"x": 500, "y": 300},
    )
    capture_markdown("Action 1 执行中")
    
    # Complete action 1
    runtime.complete_node_action(
        cu_runtime_id,
        status="success",
        result_observation="成功点击登录按钮，页面跳转到主界面",
    )
    print("  ✓ Action 1 完成")
    
    # Set some internal state
    runtime.set_node_state(cu_runtime_id, "login_completed", True)
    runtime.set_node_state(cu_runtime_id, "current_page", "main_dashboard")
    
    capture_markdown("Action 1 完成")
    
    # Action 2: 输入用户名
    print("\n  Action 2: 输入用户名...")
    action2 = runtime.record_node_action(
        cu_runtime_id,
        observation="看到用户名输入框",
        reasoning="需要输入用户名",
        action_type="type",
        action_target="用户名输入框",
        action_params={"text": "admin"},
    )
    capture_markdown("Action 2 执行中")
    
    # Complete action 2
    runtime.complete_node_action(
        cu_runtime_id,
        status="success",
        result_observation="用户名输入成功",
    )
    print("  ✓ Action 2 完成")
    
    capture_markdown("Action 2 完成")
    
    # Action 3: 输入密码 (模拟失败)
    print("\n  Action 3: 输入密码 (模拟失败)...")
    action3 = runtime.record_node_action(
        cu_runtime_id,
        observation="看到密码输入框",
        reasoning="需要输入密码",
        action_type="type",
        action_target="密码输入框",
        action_params={"text": "***"},
    )
    
    # Simulate failure
    runtime.complete_node_action(
        cu_runtime_id,
        status="failed",
        error="元素未找到",
    )
    runtime.record_node_failure(cu_runtime_id, "密码输入框未找到")
    print("  ✗ Action 3 失败")
    
    capture_markdown("Action 3 失败")
    
    # Check retry
    print(f"\n  重试检查: should_retry={runtime.should_retry_node(cu_runtime_id)}")
    print(f"  连续失败次数: {runtime.get_node_failure_count(cu_runtime_id)}")
    
    # Action 4: 重试输入密码
    print("\n  Action 4: 重试输入密码...")
    runtime.increment_node_retry(cu_runtime_id)
    
    action4 = runtime.record_node_action(
        cu_runtime_id,
        observation="重新定位密码输入框",
        reasoning="上次失败，尝试使用不同的定位方式",
        action_type="type",
        action_target="密码输入框 (重试)",
        action_params={"text": "***", "selector": "#password"},
    )
    
    runtime.complete_node_action(
        cu_runtime_id,
        status="success",
        result_observation="密码输入成功",
    )
    runtime.reset_node_failures(cu_runtime_id)
    print("  ✓ Action 4 完成 (重试成功)")
    
    capture_markdown("Action 4 完成 (重试成功)")
    
    # Action 5: 点击提交
    print("\n  Action 5: 点击提交...")
    action5 = runtime.record_node_action(
        cu_runtime_id,
        observation="看到提交按钮",
        reasoning="完成输入，提交表单",
        action_type="click",
        action_target="提交按钮",
    )
    
    runtime.complete_node_action(
        cu_runtime_id,
        status="success",
        result_observation="表单提交成功，登录完成",
    )
    print("  ✓ Action 5 完成")
    
    capture_markdown("Action 5 完成 - 节点即将完成")
    
    # ========== 完成 Computer Use 节点 ==========
    
    # Update internal state
    runtime.update_node_state(cu_runtime_id, {
        "final_status": "success",
        "total_actions": 5,
        "retries": 1,
    })
    
    # Complete the node
    runtime.complete_node(
        cu_runtime_id,
        create_success_output(
            cu_runtime_id,
            history_summary=f"完成: {cu_info['instruction']} (5步, 1次重试)",
        )
    )
    
    capture_markdown("Computer Use 节点完成")
    
    # ========== 打印统计信息 ==========
    
    print("\n【步骤 3】统计信息")
    print("=" * 50)
    
    cu_exec_node = runtime.state.get_node(cu_runtime_id)
    if cu_exec_node:
        print(f"节点 ID: {cu_exec_node.id}")
        print(f"步数: {cu_exec_node.step_count}")
        print(f"重试次数: {cu_exec_node.retry_count}")
        print(f"Action 历史: {len(cu_exec_node.action_history)} 条")
        print(f"内部状态: {cu_exec_node.internal_state}")
        
        print("\nAction 详情:")
        for action in cu_exec_node.action_history:
            status_icon = "✓" if action.status == ActionStatus.SUCCESS else "✗"
            print(f"  {status_icon} Step {action.step}: {action.action_target} ({action.status.value})")
    
    # ========== 保存结果 ==========
    
    print("\n【步骤 4】保存结果")
    
    # Save markdown snapshots
    for snapshot in markdown_snapshots:
        safe_name = snapshot['name'].replace(' ', '_').replace(':', '_').replace('-', '_').replace('/', '_')
        filename = f"stage_{snapshot['stage']:02d}_{safe_name}.md"
        save_to_file(filename, snapshot["markdown"])
    
    # Save runtime state
    save_to_file("runtime_state.json", runtime.to_dict(), is_json=True)
    
    # Save frontend JSON
    frontend_data = FrontendTransformer(runtime.state).get_full_state()
    save_to_file("frontend_state.json", frontend_data, is_json=True)
    
    print("\n" + "=" * 70)
    print("✅ 测试完成！")
    print(f"结果保存到: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
