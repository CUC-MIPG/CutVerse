"""
Test RuntimeStateManager with If-Else Workflow

This test simulates a workflow with if-else branching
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
WORKFLOW_UUID = "aa8bf8bb-efb6-4f05-b4dc-0efa4545f960"
OUTPUT_DIR = "tests/output/runtime_if_else_test"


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


def print_graph_structure(graph_manager: GraphManager):
    """Print the graph structure for understanding"""
    print("\n【Graph 结构分析】")
    print("=" * 60)
    
    # Print all nodes
    print("\n节点列表:")
    node_types = {}
    for node_id, node in graph_manager.nodes.items():
        node_type = node.get("data", {}).get("type", "unknown")
        node_title = node.get("data", {}).get("title", node_id)
        parent = node.get("parentNode", None)
        instruction = node.get("data", {}).get("instruction", "")
        condition = node.get("data", {}).get("condition", "")
        
        if node_type not in node_types:
            node_types[node_type] = []
        node_types[node_type].append(node_id)
        
        parent_info = f" (parent: {parent})" if parent else ""
        extra_info = ""
        if instruction:
            extra_info = f" [instruction: {instruction[:30]}...]" if len(instruction) > 30 else f" [instruction: {instruction}]"
        if condition:
            extra_info = f" [condition: {condition[:30]}...]" if len(condition) > 30 else f" [condition: {condition}]"
        
        print(f"  - [{node_type}] {node_title} ({node_id[:20]}...){parent_info}{extra_info}")
    
    print("\n节点类型统计:")
    for ntype, nids in node_types.items():
        print(f"  - {ntype}: {len(nids)} 个")
    
    # Print edges
    print("\n边列表 (source -> target):")
    for edge in graph_manager.edges:
        source = edge.get("source", "?")
        target = edge.get("target", "?")
        edge_data = edge.get("data", {})
        condition = edge_data.get("condition", "")
        label = edge_data.get("label", "")
        
        extra = ""
        if condition:
            extra = f" [condition: {condition}]"
        if label:
            extra = f" [label: {label}]"
        
        # Get node titles for readability
        source_title = graph_manager.nodes.get(source, {}).get("data", {}).get("title", source[:15])
        target_title = graph_manager.nodes.get(target, {}).get("data", {}).get("title", target[:15])
        
        print(f"  {source_title} -> {target_title}{extra}")
    
    print("=" * 60)


def main():
    """Main test function"""
    print("=" * 70)
    print("Runtime State Manager - If-Else 工作流测试")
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
    graph_manager = GraphManager(workflow_id=WORKFLOW_UUID, task_id="test_if_else")
    print(f"✓ 节点数: {len(graph_manager.nodes)}, 边数: {len(graph_manager.edges)}")
    
    # Print graph structure
    print_graph_structure(graph_manager)
    
    # Save raw graph
    raw_graph = {
        "nodes": list(graph_manager.nodes.values()),
        "edges": graph_manager.edges,
    }
    save_to_file("00_raw_graph.json", raw_graph, is_json=True)
    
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
            "prompt": data.get("prompt", ""),
            "condition": data.get("condition", ""),
            "parent": node.get("parentNode"),
        }
    
    def get_outgoing_edges(node_id: str) -> List[Dict[str, Any]]:
        """Get all outgoing edges from a node"""
        return graph_manager.adjacency_list.get(node_id, [])
    
    def find_start_node() -> Optional[str]:
        for node_id, node in graph_manager.nodes.items():
            if node.get("data", {}).get("type") == "start":
                return node_id
        return None
    
    print("\n【步骤 2】执行工作流")
    
    # Find start node
    current_id = find_start_node()
    if not current_id:
        print("❌ 找不到 start 节点")
        return
    
    executed_nodes = set()
    
    while current_id and current_id not in executed_nodes:
        node_info = get_node_info(current_id)
        node_type = node_info["type"]
        node_title = node_info["title"]
        
        print(f"\n处理节点: {node_title} (类型: {node_type})")
        executed_nodes.add(current_id)
        
        if node_type == "start":
            # Start node
            runtime.start_node(current_id, node_title, node_type)
            capture_markdown("Start 节点")
            runtime.complete_node(
                current_id,
                create_success_output(current_id, history_summary="工作流启动")
            )
            print(f"  ✓ 完成")
            
            # Get next node
            edges = get_outgoing_edges(current_id)
            current_id = edges[0]["target"] if edges else None
            
        elif node_type == "if-else":
            # If-Else node
            runtime.start_node(current_id, node_title, node_type)
            capture_markdown(f"If-Else 判断: {node_title}")
            
            # Get outgoing edges (branches)
            edges = get_outgoing_edges(current_id)
            print(f"  分支数: {len(edges)}")
            
            for i, edge in enumerate(edges):
                target_id = edge["target"]
                target_info = get_node_info(target_id)
                edge_label = edge.get("data", {}).get("label", f"分支 {i+1}")
                print(f"    - {edge_label}: {target_info['title']}")
            
            # Simulate choosing the first branch (or based on condition)
            chosen_edge = edges[0] if edges else None
            chosen_branch_id = chosen_edge["target"] if chosen_edge else None
            chosen_label = chosen_edge.get("data", {}).get("label", "默认分支") if chosen_edge else "无"
            
            # Mark other branches as skipped
            for edge in edges[1:]:
                skipped_id = edge["target"]
                skipped_info = get_node_info(skipped_id)
                runtime.skip_node(
                    skipped_id,
                    skipped_info["title"],
                    skipped_info["type"],
                    reason=f"未选择此分支"
                )
                print(f"  ⊘ 跳过分支: {skipped_info['title']}")
            
            # Complete if-else with chosen branch
            output = create_success_output(
                current_id,
                history_summary=f"选择分支: {chosen_label}",
            )
            output.chosen_branch_id = chosen_branch_id
            runtime.complete_node(current_id, output)
            print(f"  ✓ 选择: {chosen_label}")
            
            capture_markdown(f"选择分支: {chosen_label}")
            
            current_id = chosen_branch_id
            
        elif node_type == "end":
            # End node
            runtime.start_node(current_id, node_title, node_type)
            runtime.complete_node(
                current_id,
                create_success_output(current_id, history_summary="工作流完成")
            )
            runtime.complete_workflow()
            capture_markdown("工作流完成")
            print(f"  ✓ 工作流完成")
            break
            
        elif node_type == "loop":
            # Loop node - execute one iteration
            loop_id = current_id
            runtime.start_node(loop_id, node_title, node_type)
            capture_markdown(f"进入循环: {node_title}")
            
            # Find loop-start inside this loop
            loop_start_id = None
            for nid, n in graph_manager.nodes.items():
                if n.get("parentNode") == loop_id and n.get("data", {}).get("type") == "loop-start":
                    loop_start_id = nid
                    break
            
            if loop_start_id:
                runtime.start_loop_iteration(loop_id)
                print(f"  → 开始迭代 1")
                
                # Execute nodes inside loop
                inner_current = loop_start_id
                while inner_current:
                    inner_info = get_node_info(inner_current)
                    inner_type = inner_info["type"]
                    inner_title = inner_info["title"]
                    
                    if inner_current in executed_nodes:
                        break
                    executed_nodes.add(inner_current)
                    
                    exec_node = runtime.start_node(
                        inner_current,
                        inner_title,
                        inner_type,
                        parent_id=loop_id,
                        input_data={"instruction": inner_info.get("instruction", "")}
                    )
                    
                    if inner_type in ["computer-use", "computer-use-gui"]:
                        capture_markdown(f"执行: {inner_title}")
                    
                    summary = inner_info.get("instruction") or f"完成: {inner_title}"
                    output = create_success_output(exec_node.id, history_summary=summary)
                    
                    if inner_type == "loop-end":
                        output.break_loop = True
                        runtime.complete_node(exec_node.id, output)
                        print(f"    ✓ {inner_title} (循环结束)")
                        break
                    
                    runtime.complete_node(exec_node.id, output)
                    print(f"    ✓ {inner_title}")
                    
                    # Get next node inside loop
                    edges = get_outgoing_edges(inner_current)
                    if edges:
                        next_id = edges[0]["target"]
                        next_info = get_node_info(next_id)
                        if next_info["parent"] == loop_id:
                            inner_current = next_id
                        else:
                            break
                    else:
                        break
                
                runtime.complete_loop_iteration(loop_id, "迭代完成")
            
            runtime.complete_node(
                loop_id,
                create_success_output(loop_id, history_summary="循环完成")
            )
            capture_markdown("循环完成")
            
            # Get next node after loop
            edges = get_outgoing_edges(loop_id)
            current_id = edges[0]["target"] if edges else None
            
        else:
            # Other nodes (computer-use, llm, etc.)
            exec_node = runtime.start_node(
                current_id,
                node_title,
                node_type,
                input_data={"instruction": node_info.get("instruction", "")}
            )
            
            if node_type in ["computer-use", "computer-use-gui", "llm", "mcp"]:
                capture_markdown(f"执行: {node_title}")
            
            summary = node_info.get("instruction") or f"完成: {node_title}"
            runtime.complete_node(
                exec_node.id,
                create_success_output(exec_node.id, history_summary=summary)
            )
            print(f"  ✓ 完成")
            
            # Get next node
            edges = get_outgoing_edges(current_id)
            current_id = edges[0]["target"] if edges else None
    
    # Save all snapshots
    print("\n【步骤 3】保存结果")
    
    save_to_file("01_all_snapshots.json", markdown_snapshots, is_json=True)
    
    for snapshot in markdown_snapshots:
        # Sanitize filename - replace problematic characters
        safe_name = snapshot['name'].replace(' ', '_').replace(':', '_').replace('-', '_').replace('/', '_')
        filename = f"stage_{snapshot['stage']:02d}_{safe_name}.md"
        save_to_file(filename, snapshot["markdown"])
    
    # Final summary
    print("\n" + "=" * 70)
    print("最终状态摘要:")
    print(f"  - 已完成节点: {len(runtime.get_completed_nodes())}")
    print(f"  - 工作流状态: {runtime.state.status}")
    print(f"  - 变量: {runtime.state.variables}")
    print("=" * 70)
    print(f"✅ 测试完成！结果保存到: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
