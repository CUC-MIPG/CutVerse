"""
Test RuntimeStateManager with Two Loop Iterations

This test simulates a workflow with a loop that runs TWO iterations
to show how the markdown output looks at different stages.
"""

import os
import sys
import json
import yaml
import time
from datetime import datetime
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
)
from useit_ai_run.runtime.protocols import create_success_output


# Test configuration
WORKFLOW_UUID = "bd41feef-4a35-406d-b219-40d7216ce735"
OUTPUT_DIR = "tests/output/runtime_two_iterations_test"
NUM_ITERATIONS = 2  # Run 2 iterations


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
    print("Runtime State Manager - 两次迭代测试")
    print(f"Workflow UUID: {WORKFLOW_UUID}")
    print(f"迭代次数: {NUM_ITERATIONS}")
    print("=" * 70)
    
    # Setup
    ensure_output_dir()
    
    # Load config and initialize Supabase
    config = load_config()
    if not SupabaseManager.is_initialized():
        SupabaseManager.initialize_from_config(config)
    
    # Download graph
    print("\n【步骤 1】下载 Graph")
    graph_manager = GraphManager(workflow_id=WORKFLOW_UUID, task_id="test_two_iter")
    print(f"✓ 节点数: {len(graph_manager.nodes)}, 边数: {len(graph_manager.edges)}")
    
    # Create runtime
    runtime = RuntimeStateManager(
        workflow_id=WORKFLOW_UUID,
        run_id=f"test_run_{int(time.time())}",
        initial_variables={"user": "test_user", "iteration_count": 0}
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
            "prompt": data.get("prompt", ""),
            "parent": node.get("parentNode"),
        }
    
    def get_next_node_id(current_id: str) -> Optional[str]:
        edges = graph_manager.adjacency_list.get(current_id, [])
        return edges[0]["target"] if edges else None
    
    print("\n【步骤 2】执行工作流（两次迭代）")
    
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
    loop_id = get_next_node_id(start_node_id)
    loop_info = get_node_info(loop_id)
    
    # Start loop
    runtime.start_node(loop_id, loop_info["title"], loop_info["type"])
    capture_markdown("进入循环")
    
    # Find loop-start
    loop_start_id = None
    for nid, n in graph_manager.nodes.items():
        if n.get("parentNode") == loop_id and n.get("data", {}).get("type") == "loop-start":
            loop_start_id = nid
            break
    
    # Execute multiple iterations
    for iteration_num in range(1, NUM_ITERATIONS + 1):
        print(f"\n{'='*50}")
        print(f"开始迭代 {iteration_num}")
        print(f"{'='*50}")
        
        runtime.start_loop_iteration(loop_id)
        runtime.set_variable("iteration_count", iteration_num)
        
        capture_markdown(f"迭代 {iteration_num} 开始")
        
        # Execute nodes inside loop
        inner_current = loop_start_id
        while inner_current:
            inner_info = get_node_info(inner_current)
            inner_type = inner_info["type"]
            inner_title = inner_info["title"]
            
            exec_node = runtime.start_node(
                inner_current,
                inner_title,
                inner_type,
                parent_id=loop_id,
                input_data={
                    "instruction": inner_info.get("instruction", ""),
                    "prompt": inner_info.get("prompt", ""),
                }
            )
            
            # Capture markdown for computer-use nodes
            if inner_type in ["computer-use", "computer-use-gui"]:
                capture_markdown(f"迭代 {iteration_num} - 执行: {inner_title}")
            
            # Create summary
            if inner_info.get("instruction"):
                summary = f"执行: {inner_info['instruction']} (迭代 {iteration_num})"
            elif inner_info.get("prompt"):
                summary = f"执行: {inner_info['prompt']} (迭代 {iteration_num})"
            else:
                summary = f"完成: {inner_title} (迭代 {iteration_num})"
            
            output = create_success_output(exec_node.id, history_summary=summary)
            
            # Check if loop-end
            if inner_type == "loop-end":
                # Only break on the last iteration
                if iteration_num >= NUM_ITERATIONS:
                    output.break_loop = True
                    runtime.complete_node(exec_node.id, output)
                    print(f"  ✓ {inner_title} (循环结束)")
                else:
                    # Continue to next iteration
                    output.break_loop = False
                    runtime.complete_node(exec_node.id, output)
                    print(f"  ✓ {inner_title} (继续下一次迭代)")
                break
            
            runtime.complete_node(exec_node.id, output)
            print(f"  ✓ {inner_title}")
            
            # Get next node inside loop
            inner_current = get_next_node_id(inner_current)
            if inner_current:
                next_info = get_node_info(inner_current)
                if next_info["parent"] != loop_id:
                    break
        
        # Complete iteration
        runtime.complete_loop_iteration(loop_id, f"第 {iteration_num} 次迭代完成")
        capture_markdown(f"迭代 {iteration_num} 完成")
    
    # Complete loop
    runtime.complete_node(
        loop_id,
        create_success_output(loop_id, history_summary=f"循环完成 ({NUM_ITERATIONS} 次迭代)")
    )
    capture_markdown("循环完成")
    
    # Execute end node
    end_id = get_next_node_id(loop_id)
    end_info = get_node_info(end_id)
    
    runtime.start_node(end_id, end_info["title"], end_info["type"])
    runtime.complete_node(
        end_id,
        create_success_output(end_id, history_summary="工作流完成")
    )
    runtime.complete_workflow()
    capture_markdown("工作流完成")
    
    # Save all snapshots
    print("\n【步骤 3】保存结果")
    
    save_to_file("00_all_snapshots.json", markdown_snapshots, is_json=True)
    
    for snapshot in markdown_snapshots:
        filename = f"stage_{snapshot['stage']:02d}_{snapshot['name'].replace(' ', '_').replace('-', '_')}.md"
        save_to_file(filename, snapshot["markdown"])
    
    # Final summary
    print("\n" + "=" * 70)
    print("最终状态摘要:")
    print(f"  - 迭代次数: {runtime.state.variables.get('iteration_count')}")
    print(f"  - 已完成节点: {len(runtime.get_completed_nodes())}")
    print(f"  - 工作流状态: {runtime.state.status}")
    print("=" * 70)
    print(f"✅ 测试完成！结果保存到: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
