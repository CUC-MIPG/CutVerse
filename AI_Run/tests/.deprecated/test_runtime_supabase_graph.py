"""
Test RuntimeStateManager with Graph from Supabase

This test:
1. Downloads graph from Supabase using workflow UUID
2. Simulates workflow execution using RuntimeStateManager
3. Generates AI Markdown at different stages
4. Saves all results to disk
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
OUTPUT_DIR = "tests/output/runtime_supabase_test"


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


def test_download_graph_from_supabase():
    """Test downloading graph from Supabase"""
    print("\n" + "=" * 70)
    print("【步骤 1】从 Supabase 下载 Graph")
    print("=" * 70)
    
    # Load config and initialize Supabase
    config = load_config()
    
    if not SupabaseManager.is_initialized():
        SupabaseManager.initialize_from_config(config)
        print("✓ Supabase client initialized")
    
    # Download graph using GraphManager
    print(f"\n正在下载 workflow: {WORKFLOW_UUID}")
    
    try:
        graph_manager = GraphManager(workflow_id=WORKFLOW_UUID, task_id="test_task_001")
        print(f"✓ Graph 下载成功!")
        print(f"  - 节点数: {len(graph_manager.nodes)}")
        print(f"  - 边数: {len(graph_manager.edges)}")
        
        # Save raw graph data
        raw_graph = {
            "nodes": list(graph_manager.nodes.values()),
            "edges": graph_manager.edges,
        }
        save_to_file("01_raw_graph.json", raw_graph, is_json=True)
        
        # Print node summary
        print("\n节点列表:")
        node_types = {}
        for node_id, node in graph_manager.nodes.items():
            node_type = node.get("data", {}).get("type", "unknown")
            node_title = node.get("data", {}).get("title", node_id)
            parent = node.get("parentNode", None)
            
            if node_type not in node_types:
                node_types[node_type] = []
            node_types[node_type].append(node_id)
            
            parent_info = f" (parent: {parent})" if parent else ""
            print(f"  - [{node_type}] {node_title}{parent_info}")
        
        print("\n节点类型统计:")
        for ntype, nids in node_types.items():
            print(f"  - {ntype}: {len(nids)} 个")
        
        return graph_manager
        
    except Exception as e:
        print(f"✗ 下载失败: {e}")
        raise


def simulate_workflow_execution(graph_manager: GraphManager) -> RuntimeStateManager:
    """Simulate workflow execution and generate markdown at each stage"""
    print("\n" + "=" * 70)
    print("【步骤 2】模拟工作流执行")
    print("=" * 70)
    
    # Create runtime state manager
    runtime = RuntimeStateManager(
        workflow_id=WORKFLOW_UUID,
        run_id=f"test_run_{int(time.time())}",
        initial_variables={"user": "test_user", "test_mode": True}
    )
    
    markdown_snapshots = []
    stage_counter = [0]
    
    def capture_markdown(stage_name: str):
        """Capture markdown at current stage"""
        stage_counter[0] += 1
        
        # Generate markdown WITHOUT full plan (only executed nodes)
        md_executed_only = AIMarkdownTransformer(runtime.state).transform()
        
        # Generate markdown WITH full plan (including pending nodes from graph)
        md_with_pending = AIMarkdownTransformer(
            runtime.state,
            graph_nodes=graph_manager.nodes,
            graph_edges=graph_manager.edges,
        ).transform()
        
        markdown_snapshots.append({
            "stage": stage_counter[0],
            "name": stage_name,
            "markdown_executed_only": md_executed_only,
            "markdown_with_pending": md_with_pending,
            "timestamp": datetime.now().isoformat()
        })
        print(f"\n  📸 捕获 Markdown (阶段 {stage_counter[0]}: {stage_name})")
    
    def get_node_info(node_id: str) -> Dict[str, Any]:
        """Get node info from graph"""
        node = graph_manager.nodes.get(node_id, {})
        data = node.get("data", {})
        return {
            "id": node_id,
            "type": data.get("type", "unknown"),
            "title": data.get("title", node_id),
            "instruction": data.get("instruction", ""),
            "parent": node.get("parentNode"),
        }
    
    def get_next_node_id(current_id: str) -> Optional[str]:
        """Get next node from adjacency list"""
        edges = graph_manager.adjacency_list.get(current_id, [])
        return edges[0]["target"] if edges else None
    
    # Find start node
    start_node_id = graph_manager._find_start_node_id()
    if not start_node_id:
        print("✗ 未找到 start 节点")
        return runtime
    
    print(f"\n开始执行工作流...")
    print(f"起始节点: {start_node_id}")
    
    # Execute start node
    start_info = get_node_info(start_node_id)
    runtime.start_node(start_node_id, start_info["title"], start_info["type"])
    capture_markdown("Start 节点执行中")
    
    runtime.complete_node(
        start_node_id,
        create_success_output(start_node_id, history_summary="工作流启动")
    )
    print(f"  ✓ 完成: {start_info['title']}")
    
    # Get next node (should be loop or other)
    current_id = get_next_node_id(start_node_id)
    
    while current_id:
        node_info = get_node_info(current_id)
        node_type = node_info["type"]
        node_title = node_info["title"]
        parent_id = node_info["parent"]
        
        print(f"\n处理节点: {node_title} (类型: {node_type})")
        
        if node_type == "loop":
            # Handle loop
            loop_node = runtime.start_node(current_id, node_title, node_type)
            capture_markdown(f"进入循环: {node_title}")
            
            # Find loop-start inside this loop
            loop_start_id = None
            for nid, n in graph_manager.nodes.items():
                if n.get("parentNode") == current_id and n.get("data", {}).get("type") == "loop-start":
                    loop_start_id = nid
                    break
            
            if loop_start_id:
                # Execute one iteration
                runtime.start_loop_iteration(current_id)
                print(f"  → 开始迭代 1")
                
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
                        parent_id=current_id,
                        input_data={"instruction": inner_info.get("instruction", "")}
                    )
                    
                    if inner_type in ["computer-use", "computer-use-gui"]:
                        capture_markdown(f"执行: {inner_title}")
                    
                    # Create summary based on node type
                    if inner_info.get("instruction"):
                        summary = f"执行: {inner_info['instruction']}"
                    else:
                        summary = f"完成: {inner_title}"
                    
                    output = create_success_output(exec_node.id, history_summary=summary)
                    
                    # If loop-end, break the loop
                    if inner_type == "loop-end":
                        output.break_loop = True
                        runtime.complete_node(exec_node.id, output)
                        print(f"    ✓ {inner_title} (循环结束)")
                        break
                    
                    runtime.complete_node(exec_node.id, output)
                    print(f"    ✓ {inner_title}")
                    
                    # Get next node inside loop
                    inner_current = get_next_node_id(inner_current)
                    # Stop if we exit the loop
                    if inner_current:
                        next_info = get_node_info(inner_current)
                        if next_info["parent"] != current_id:
                            break
                
                # Complete iteration
                runtime.complete_loop_iteration(current_id, "迭代完成")
            
            # Complete loop
            runtime.complete_node(
                current_id,
                create_success_output(current_id, history_summary="循环完成")
            )
            capture_markdown("循环完成")
            print(f"  ✓ 循环完成")
            
        elif node_type == "end":
            # Handle end node
            runtime.start_node(current_id, node_title, node_type)
            runtime.complete_node(
                current_id,
                create_success_output(current_id, history_summary="工作流完成")
            )
            runtime.complete_workflow()
            capture_markdown("工作流完成")
            print(f"  ✓ 工作流完成")
            break
            
        else:
            # Handle other nodes (outside loop)
            if not parent_id:  # Only handle top-level nodes here
                exec_node = runtime.start_node(current_id, node_title, node_type)
                runtime.complete_node(
                    exec_node.id,
                    create_success_output(exec_node.id, history_summary=f"完成: {node_title}")
                )
                print(f"  ✓ {node_title}")
        
        # Get next node
        current_id = get_next_node_id(current_id)
    
    # Save all markdown snapshots
    save_to_file("02_markdown_snapshots.json", markdown_snapshots, is_json=True)
    
    # Save individual markdown files (both versions)
    for snapshot in markdown_snapshots:
        stage_name = snapshot['name'].replace(' ', '_').replace(':', '')
        
        # Save executed-only version
        filename_executed = f"03a_markdown_stage_{snapshot['stage']:02d}_{stage_name}_executed_only.md"
        save_to_file(filename_executed, snapshot["markdown_executed_only"])
        
        # Save with-pending version (includes pending nodes from graph)
        filename_pending = f"03b_markdown_stage_{snapshot['stage']:02d}_{stage_name}_with_pending.md"
        save_to_file(filename_pending, snapshot["markdown_with_pending"])
    
    return runtime, graph_manager  # Return graph_manager for final outputs


def generate_final_outputs(runtime: RuntimeStateManager, graph_manager: GraphManager):
    """Generate and save final outputs"""
    print("\n" + "=" * 70)
    print("【步骤 3】生成最终输出")
    print("=" * 70)
    
    # Final AI Markdown (executed only)
    final_md = AIMarkdownTransformer(runtime.state).transform()
    save_to_file("04a_final_ai_markdown_executed_only.md", final_md)
    
    # Final AI Markdown (with pending nodes from graph)
    final_md_with_pending = AIMarkdownTransformer(
        runtime.state,
        graph_nodes=graph_manager.nodes,
        graph_edges=graph_manager.edges,
    ).transform()
    save_to_file("04b_final_ai_markdown_with_pending.md", final_md_with_pending)
    
    # AI Markdown with history
    md_with_history = AIMarkdownTransformer(runtime.state, include_history=True).transform()
    save_to_file("05_final_ai_markdown_with_history.md", md_with_history)
    
    # Frontend JSON
    frontend_json = FrontendTransformer(runtime.state).get_full_state()
    save_to_file("06_frontend_state.json", frontend_json, is_json=True)
    
    # Progress summary
    progress = FrontendTransformer(runtime.state).get_progress_summary()
    save_to_file("07_progress_summary.json", progress, is_json=True)
    
    # Runtime state (for persistence)
    runtime_state = runtime.to_dict()
    save_to_file("08_runtime_state.json", runtime_state, is_json=True)
    
    # Print summary
    print("\n最终状态摘要:")
    print(f"  - Workflow ID: {runtime.state.workflow_id}")
    print(f"  - Run ID: {runtime.state.run_id}")
    print(f"  - Status: {runtime.state.status}")
    print(f"  - Variables: {list(runtime.state.variables.keys())}")
    print(f"  - Completed Nodes: {len(runtime.get_completed_nodes())}")
    
    print("\n最终 AI Markdown (仅已执行节点):")
    print("-" * 50)
    print(final_md)
    print("-" * 50)
    
    print("\n最终 AI Markdown (包含待执行节点):")
    print("-" * 50)
    print(final_md_with_pending)
    print("-" * 50)


def generate_test_report():
    """Generate a test report"""
    print("\n" + "=" * 70)
    print("【步骤 4】生成测试报告")
    print("=" * 70)
    
    report = f"""# Runtime State Manager 测试报告

## 测试信息
- **测试时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
- **Workflow UUID**: {WORKFLOW_UUID}
- **输出目录**: {OUTPUT_DIR}

## 测试步骤

### 1. 从 Supabase 下载 Graph
- 使用 `GraphManager` 从 Supabase 数据库下载 workflow 定义
- 解析节点和边信息
- 输出: `01_raw_graph.json`

### 2. 模拟工作流执行
- 使用 `RuntimeStateManager` 跟踪执行状态
- 在关键阶段捕获 AI Markdown 快照
- 输出: `02_markdown_snapshots.json`, `03_markdown_stage_*.md`

### 3. 生成最终输出
- AI Markdown (给 AI 看的上下文)
- Frontend JSON (给前端渲染用)
- Progress Summary (进度摘要)
- Runtime State (可持久化的状态)

## 输出文件列表
- `01_raw_graph.json` - 原始 graph 数据
- `02_markdown_snapshots.json` - 各阶段 Markdown 快照
- `03_markdown_stage_*.md` - 各阶段 Markdown 文件
- `04_final_ai_markdown.md` - 最终 AI Markdown
- `05_final_ai_markdown_with_history.md` - 带历史的 AI Markdown
- `06_frontend_state.json` - 前端状态 JSON
- `07_progress_summary.json` - 进度摘要
- `08_runtime_state.json` - 运行时状态 (可恢复)

## 关键发现

### RuntimeStateManager 与 GraphManager 的关系
- `RuntimeStateManager` **不能直接访问** graph
- 需要单独创建 `GraphManager` 实例来获取 workflow 定义
- 两者协调使用：GraphManager 提供定义，RuntimeStateManager 跟踪状态

### AI Markdown 的两种模式
1. **仅已执行节点** (`*_executed_only.md`)
   - 只显示已经开始执行的节点
   - 适合查看已完成的工作

2. **包含待执行节点** (`*_with_pending.md`)
   - 显示完整的计划，包括尚未执行的节点
   - 待执行节点标记为 `[ ]`
   - 更容易了解整体进展和剩余工作

### AI Markdown 的用途
- 提供给 AI 的上下文信息
- 包含：全局变量、当前计划（TODO 树）
- 循环迭代会被折叠，只显示摘要
- 跳过的节点不会显示
"""
    
    save_to_file("00_test_report.md", report)
    print("✓ 测试报告已生成")


def main():
    """Main test function"""
    print("=" * 70)
    print("Runtime State Manager + Supabase Graph 集成测试")
    print(f"Workflow UUID: {WORKFLOW_UUID}")
    print("=" * 70)
    
    try:
        # Setup
        ensure_output_dir()
        
        # Step 1: Download graph from Supabase
        graph_manager = test_download_graph_from_supabase()
        
        # Step 2: Simulate workflow execution
        runtime, graph_manager = simulate_workflow_execution(graph_manager)
        
        # Step 3: Generate final outputs
        generate_final_outputs(runtime, graph_manager)
        
        # Step 4: Generate test report
        generate_test_report()
        
        print("\n" + "=" * 70)
        print("✅ 测试完成！所有结果已保存到: " + OUTPUT_DIR)
        print("=" * 70)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())
