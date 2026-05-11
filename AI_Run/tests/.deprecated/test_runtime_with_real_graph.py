"""
Test RuntimeStateManager with Real Graph Data

This test uses a real graph structure to demonstrate how RuntimeStateManager
works with GraphManager to execute workflows.
"""

import json
from typing import Dict, Any, Optional, List

from useit_ai_run.runtime import (
    RuntimeStateManager,
    NodeOutputProtocol,
    AIMarkdownTransformer,
    FrontendTransformer,
    NodeStatus,
)
from useit_ai_run.runtime.protocols import create_success_output, create_error_output


# Real graph data provided by user
REAL_GRAPH_DATA = {
  "edges": [
    {
      "id": "start_9ea2f9ff2d11-default-1767450123063629-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "start_9ea2f9ff2d11",
      "target": "1767450123063629"
    },
    {
      "id": "1767450123063629-default-end_47bab53f66a9-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "1767450123063629",
      "target": "end_47bab53f66a9"
    },
    {
      "id": "1767450123063737-start-default-1767530853810734-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "1767450123063737-start",
      "target": "1767530853810734"
    },
    {
      "id": "1767530853810734-default-1767450226463534-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "1767530853810734",
      "target": "1767450226463534"
    },
    {
      "id": "1767450226463534-default-1767530922510590-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "1767450226463534",
      "target": "1767530922510590"
    },
    {
      "id": "1767530922510590-default-1767450123063129-end-default",
      "data": {"isInLoop": False},
      "type": "custom",
      "source": "1767530922510590",
      "target": "1767450123063129-end"
    }
  ],
  "nodes": [
    {
      "id": "start_9ea2f9ff2d11",
      "data": {
        "desc": "测试",
        "type": "start",
        "title": "Start",
        "selected": False,
        "variables": []
      },
      "type": "custom"
    },
    {
      "id": "end_47bab53f66a9",
      "data": {
        "desc": "",
        "type": "end",
        "title": "End",
        "outputs": [],
        "selected": False
      },
      "type": "custom"
    },
    {
      "id": "1767450123063629",
      "data": {
        "desc": "",
        "type": "loop",
        "title": "Loop",
        "selected": False,
        "max_iterations": 10
      },
      "type": "custom"
    },
    {
      "id": "1767450123063737-start",
      "data": {
        "desc": "",
        "type": "loop-start",
        "title": "Start",
        "selected": False
      },
      "type": "custom",
      "parentNode": "1767450123063629"
    },
    {
      "id": "1767450123063129-end",
      "data": {
        "desc": "",
        "type": "loop-end",
        "title": "Loop End",
        "selected": False
      },
      "type": "custom",
      "parentNode": "1767450123063629"
    },
    {
      "id": "1767450226463534",
      "data": {
        "desc": "",
        "type": "computer-use",
        "model": "openai-computer-use-preview",
        "title": "Computer Use",
        "selected": False,
        "task_tips": "",
        "action_type": "gui",
        "instruction": "填写报销表格"
      },
      "type": "custom",
      "parentNode": "1767450123063629"
    },
    {
      "id": "1767530853810734",
      "data": {
        "desc": "",
        "type": "computer-use",
        "model": "openai-computer-use-preview",
        "title": "Computer Use",
        "selected": False,
        "task_tips": "",
        "action_type": "gui",
        "instruction": "打开SEP系统"
      },
      "type": "custom",
      "parentNode": "1767450123063629"
    },
    {
      "id": "1767530922510590",
      "data": {
        "desc": "",
        "type": "tool-use",
        "title": "Tool Use",
        "prompt": "上传报销文件",
        "selected": False
      },
      "type": "custom",
      "parentNode": "1767450123063629"
    }
  ]
}


class MockGraphManager:
    """Mock GraphManager that simulates loading from Supabase/file"""
    
    def __init__(self, graph_data: dict):
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []
        self.adjacency_list: Dict[str, List[Dict[str, Any]]] = {}
        
        # Build nodes dictionary
        for node_data in graph_data.get("nodes", []):
            self.nodes[node_data["id"]] = node_data
        
        # Build edges and adjacency list
        self.edges = graph_data.get("edges", [])
        for edge in self.edges:
            source_id = edge["source"]
            if source_id not in self.adjacency_list:
                self.adjacency_list[source_id] = []
            self.adjacency_list[source_id].append(edge)
    
    def _find_start_node_id(self) -> Optional[str]:
        """Find the start node ID"""
        for node_id, node_data in self.nodes.items():
            if node_data.get("data", {}).get("type") == "start":
                return node_id
        return None
    
    def get_node_info(self, node_id: str) -> Dict[str, Any]:
        """Get node information by ID"""
        node = self.nodes.get(node_id)
        if not node:
            return {}
        data = node.get("data", {})
        return {
            "id": node_id,
            "type": data.get("type", "unknown"),
            "title": data.get("title", node_id),
            "instruction": data.get("instruction", ""),
            "parent_node": node.get("parentNode"),
        }
    
    def get_next_node_id(self, current_node_id: str) -> Optional[str]:
        """Get the next node ID from adjacency list"""
        edges = self.adjacency_list.get(current_node_id, [])
        if edges:
            return edges[0]["target"]
        return None
    
    def is_node_in_loop(self, node_id: str) -> bool:
        """Check if a node is inside a loop"""
        node = self.nodes.get(node_id)
        return node.get("parentNode") is not None if node else False
    
    def get_loop_parent(self, node_id: str) -> Optional[str]:
        """Get the parent loop ID for a node"""
        node = self.nodes.get(node_id)
        return node.get("parentNode") if node else None


def test_load_graph_structure():
    """Test loading and understanding the graph structure"""
    graph = MockGraphManager(REAL_GRAPH_DATA)
    
    # Check nodes loaded
    assert len(graph.nodes) == 8
    print(f"\n✓ Loaded {len(graph.nodes)} nodes")
    
    # Check edges loaded
    assert len(graph.edges) == 6
    print(f"✓ Loaded {len(graph.edges)} edges")
    
    # Find start node
    start_id = graph._find_start_node_id()
    assert start_id == "start_9ea2f9ff2d11"
    print(f"✓ Found start node: {start_id}")
    
    # Check node types
    node_types = {}
    for node_id, node in graph.nodes.items():
        node_type = node.get("data", {}).get("type", "unknown")
        if node_type not in node_types:
            node_types[node_type] = []
        node_types[node_type].append(node_id)
    
    print(f"\n节点类型分布:")
    for ntype, nids in node_types.items():
        print(f"  - {ntype}: {len(nids)} 个")
    
    # Check loop structure
    loop_children = [nid for nid, n in graph.nodes.items() if n.get("parentNode") == "1767450123063629"]
    assert len(loop_children) == 5  # loop-start, loop-end, 2 computer-use, 1 tool-use
    print(f"\n✓ Loop 包含 {len(loop_children)} 个子节点")


def test_runtime_manager_cannot_access_graph():
    """Verify RuntimeStateManager doesn't have graph access"""
    manager = RuntimeStateManager(
        workflow_id="wf_test",
        run_id="run_001"
    )
    
    # RuntimeStateManager should NOT have these attributes
    assert not hasattr(manager, 'nodes'), "RuntimeStateManager should not have 'nodes'"
    assert not hasattr(manager, 'edges'), "RuntimeStateManager should not have 'edges'"
    assert not hasattr(manager, 'adjacency_list'), "RuntimeStateManager should not have 'adjacency_list'"
    
    print("\n✓ RuntimeStateManager 确认没有 graph 访问能力")
    print("  - 需要单独创建 GraphManager 实例")
    print("  - 两者协调使用来执行工作流")


def test_execute_workflow_with_graph():
    """Test executing the workflow using both GraphManager and RuntimeStateManager"""
    # 1. Load graph
    graph = MockGraphManager(REAL_GRAPH_DATA)
    
    # 2. Create runtime state manager
    runtime = RuntimeStateManager(
        workflow_id="wf_test",
        run_id="run_001",
        initial_variables={"user": "test_user"}
    )
    
    print("\n=== 开始执行工作流 ===\n")
    
    # 3. Execute start node
    start_id = graph._find_start_node_id()
    start_info = graph.get_node_info(start_id)
    
    exec_node = runtime.start_node(
        node_def_id=start_id,
        name=start_info["title"],
        original_node_type=start_info["type"],
    )
    print(f"[1] 开始节点: {start_id} (类型: {start_info['type']})")
    
    runtime.complete_node(
        start_id,
        create_success_output(start_id, history_summary="工作流启动")
    )
    print(f"    ✓ 完成")
    
    # 4. Get next node (should be loop)
    next_id = graph.get_next_node_id(start_id)
    assert next_id == "1767450123063629"  # Loop node
    
    loop_info = graph.get_node_info(next_id)
    assert loop_info["type"] == "loop"
    
    # 5. Start loop
    loop_node = runtime.start_node(
        node_def_id=next_id,
        name=loop_info["title"],
        original_node_type=loop_info["type"],
    )
    print(f"\n[2] 进入循环: {next_id} (类型: {loop_info['type']})")
    
    assert runtime.is_in_loop(), "Should be in loop now"
    print(f"    ✓ 已进入循环上下文")
    
    # 6. Start first iteration
    iteration = runtime.start_loop_iteration(next_id)
    print(f"\n[3] 开始迭代 {iteration.name}")
    
    # 7. Execute loop-start
    loop_start_id = "1767450123063737-start"
    loop_start_info = graph.get_node_info(loop_start_id)
    
    exec_loop_start = runtime.start_node(
        node_def_id=loop_start_id,
        name=loop_start_info["title"],
        original_node_type=loop_start_info["type"],
        parent_id=next_id
    )
    print(f"    [3.1] Loop Start: {loop_start_id}")
    
    runtime.complete_node(
        exec_loop_start.id,
        create_success_output(exec_loop_start.id, history_summary="循环开始")
    )
    print(f"         ✓ 完成")
    
    # 8. Execute first computer-use (打开SEP系统)
    cu1_id = "1767530853810734"
    cu1_info = graph.get_node_info(cu1_id)
    
    exec_cu1 = runtime.start_node(
        node_def_id=cu1_id,
        name=cu1_info["title"],
        original_node_type=cu1_info["type"],
        parent_id=next_id,
        input_data={"instruction": cu1_info["instruction"]}
    )
    print(f"    [3.2] Computer Use: {cu1_id}")
    print(f"         指令: {cu1_info['instruction']}")
    
    runtime.complete_node(
        exec_cu1.id,
        create_success_output(
            exec_cu1.id,
            history_summary=f"执行: {cu1_info['instruction']}",
            update_variables={"sep_opened": True}
        )
    )
    print(f"         ✓ 完成")
    
    # 9. Execute second computer-use (填写报销表格)
    cu2_id = "1767450226463534"
    cu2_info = graph.get_node_info(cu2_id)
    
    exec_cu2 = runtime.start_node(
        node_def_id=cu2_id,
        name=cu2_info["title"],
        original_node_type=cu2_info["type"],
        parent_id=next_id,
        input_data={"instruction": cu2_info["instruction"]}
    )
    print(f"    [3.3] Computer Use: {cu2_id}")
    print(f"         指令: {cu2_info['instruction']}")
    
    runtime.complete_node(
        exec_cu2.id,
        create_success_output(
            exec_cu2.id,
            history_summary=f"执行: {cu2_info['instruction']}",
            update_variables={"form_filled": True}
        )
    )
    print(f"         ✓ 完成")
    
    # 10. Execute tool-use (上传报销文件)
    tool_id = "1767530922510590"
    tool_info = graph.get_node_info(tool_id)
    
    exec_tool = runtime.start_node(
        node_def_id=tool_id,
        name=tool_info["title"],
        original_node_type=tool_info["type"],
        parent_id=next_id,
    )
    print(f"    [3.4] Tool Use: {tool_id}")
    
    runtime.complete_node(
        exec_tool.id,
        create_success_output(
            exec_tool.id,
            history_summary="上传报销文件",
            update_variables={"file_uploaded": True}
        )
    )
    print(f"         ✓ 完成")
    
    # 11. Execute loop-end
    loop_end_id = "1767450123063129-end"
    loop_end_info = graph.get_node_info(loop_end_id)
    
    exec_loop_end = runtime.start_node(
        node_def_id=loop_end_id,
        name=loop_end_info["title"],
        original_node_type=loop_end_info["type"],
        parent_id=next_id
    )
    print(f"    [3.5] Loop End: {loop_end_id}")
    
    # Simulate loop break (only one iteration)
    output = create_success_output(
        exec_loop_end.id,
        history_summary="循环结束 - 条件满足",
    )
    output.break_loop = True
    runtime.complete_node(exec_loop_end.id, output)
    print(f"         ✓ 循环结束 (break_loop=True)")
    
    # Complete iteration
    runtime.complete_loop_iteration(next_id, "完成第一次迭代")
    
    # 12. Complete loop
    runtime.complete_node(
        next_id,
        create_success_output(next_id, history_summary="循环完成")
    )
    
    # 13. Execute end node
    end_id = graph.get_next_node_id(next_id)
    assert end_id == "end_47bab53f66a9"
    
    end_info = graph.get_node_info(end_id)
    
    exec_end = runtime.start_node(
        node_def_id=end_id,
        name=end_info["title"],
        original_node_type=end_info["type"],
    )
    print(f"\n[4] 结束节点: {end_id}")
    
    runtime.complete_node(
        end_id,
        create_success_output(end_id, history_summary="工作流完成")
    )
    runtime.complete_workflow()
    print(f"    ✓ 工作流完成")
    
    # 14. Verify final state
    print("\n=== 最终状态 ===\n")
    
    # Check variables
    variables = runtime.get_variables()
    print(f"全局变量:")
    for k, v in variables.items():
        print(f"  - {k}: {v}")
    
    assert variables["sep_opened"] == True
    assert variables["form_filled"] == True
    assert variables["file_uploaded"] == True
    
    # Check completed nodes
    completed = runtime.get_completed_nodes()
    print(f"\n已完成节点: {len(completed)} 个")
    
    # Check workflow status
    assert runtime.state.status == "completed"
    print(f"\n工作流状态: {runtime.state.status}")
    
    return runtime


def test_generate_views():
    """Test generating AI Markdown and Frontend JSON views"""
    # Execute workflow first
    runtime = test_execute_workflow_with_graph()
    
    print("\n\n=== 生成视图 ===\n")
    
    # Generate AI Markdown
    ai_md = AIMarkdownTransformer(runtime.state).transform()
    print("AI Markdown 视图:")
    print("-" * 50)
    print(ai_md)
    print("-" * 50)
    
    # Generate Frontend JSON
    frontend_json = FrontendTransformer(runtime.state).get_full_state()
    print("\nFrontend JSON 视图 (部分):")
    print(f"  - workflowId: {frontend_json['workflowId']}")
    print(f"  - runId: {frontend_json['runId']}")
    print(f"  - status: {frontend_json['status']}")
    print(f"  - variables: {list(frontend_json['variables'].keys())}")
    print(f"  - executionTree 节点数: {len(frontend_json['executionTree'])}")
    
    # Get progress summary
    progress = FrontendTransformer(runtime.state).get_progress_summary()
    print(f"\n进度摘要:")
    print(f"  - 总节点数: {progress['payload']['totalNodes']}")
    print(f"  - 已完成: {progress['payload']['completedNodes']}")
    print(f"  - 进度: {progress['payload']['progressPercent']}%")


def test_persistence():
    """Test saving and loading runtime state"""
    import tempfile
    import os
    
    # Execute workflow
    runtime = test_execute_workflow_with_graph()
    
    print("\n\n=== 测试持久化 ===\n")
    
    # Save to file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        temp_path = f.name
    
    success = runtime.save_to_file(temp_path)
    assert success, "Failed to save state"
    print(f"✓ 状态已保存到: {temp_path}")
    
    # Load from file
    restored = RuntimeStateManager.load_from_file(temp_path)
    assert restored is not None, "Failed to load state"
    print(f"✓ 状态已恢复")
    
    # Verify restored state
    assert restored.state.workflow_id == runtime.state.workflow_id
    assert restored.state.run_id == runtime.state.run_id
    assert restored.state.status == runtime.state.status
    assert restored.state.variables == runtime.state.variables
    print(f"✓ 状态验证通过")
    
    # Cleanup
    os.unlink(temp_path)
    print(f"✓ 临时文件已清理")


if __name__ == "__main__":
    print("=" * 60)
    print("Runtime State Manager 测试 (使用真实 Graph 数据)")
    print("=" * 60)
    
    # Test 1: Load graph structure
    print("\n【测试 1】加载 Graph 结构")
    test_load_graph_structure()
    
    # Test 2: Verify RuntimeStateManager cannot access graph
    print("\n【测试 2】验证 RuntimeStateManager 无法直接访问 Graph")
    test_runtime_manager_cannot_access_graph()
    
    # Test 3: Execute workflow
    print("\n【测试 3】执行工作流")
    test_execute_workflow_with_graph()
    
    # Test 4: Generate views
    print("\n【测试 4】生成视图")
    test_generate_views()
    
    # Test 5: Persistence
    print("\n【测试 5】持久化")
    test_persistence()
    
    print("\n" + "=" * 60)
    print("所有测试通过！")
    print("=" * 60)
