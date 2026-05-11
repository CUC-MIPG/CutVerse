"""
Integration Test: RuntimeStateManager with GraphManager

This test demonstrates how to use RuntimeStateManager together with GraphManager
to execute a workflow. It shows that RuntimeStateManager cannot directly access
graph, but they can be used together in coordination.
"""

import pytest
import json
import tempfile
import os
from pathlib import Path

from useit_ai_run.runtime import (
    RuntimeStateManager,
    NodeOutputProtocol,
    AIMarkdownTransformer,
    FrontendTransformer,
)
from useit_ai_run.runtime.protocols import create_success_output, create_error_output


# Mock GraphManager for testing (simulating graph structure)
class MockGraphManager:
    """Mock GraphManager for testing purposes"""
    
    def __init__(self, graph_data: dict):
        self.nodes = {}
        self.edges = []
        self.adjacency_list = {}
        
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
    
    def _find_start_node_id(self):
        """Find the start node ID"""
        for node_id, node_data in self.nodes.items():
            if node_data.get("data", {}).get("type") == "start":
                return node_id
        return None


class TestRuntimeWithGraph:
    """Tests demonstrating RuntimeStateManager + GraphManager integration"""
    
    def test_runtime_manager_cannot_access_graph_directly(self):
        """Test that RuntimeStateManager doesn't have graph access"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc"
        )
        
        # RuntimeStateManager should not have graph-related attributes
        assert not hasattr(manager, 'nodes')
        assert not hasattr(manager, 'edges')
        assert not hasattr(manager, 'adjacency_list')
        assert not hasattr(manager.state, 'nodes')
    
    def test_coordinate_graph_and_runtime(self):
        """Test coordinating GraphManager and RuntimeStateManager"""
        # Create a simple graph structure
        graph_data = {
            "nodes": [
                {
                    "id": "start",
                    "type": "custom",
                    "data": {
                        "type": "start",
                        "title": "Start Node"
                    }
                },
                {
                    "id": "action_1",
                    "type": "custom",
                    "data": {
                        "type": "computer-use",
                        "title": "First Action"
                    }
                },
                {
                    "id": "end",
                    "type": "custom",
                    "data": {
                        "type": "end",
                        "title": "End Node"
                    }
                }
            ],
            "edges": [
                {"source": "start", "target": "action_1"},
                {"source": "action_1", "target": "end"}
            ]
        }
        
        # 1. Create GraphManager (mock)
        graph_manager = MockGraphManager(graph_data)
        
        # 2. Create RuntimeStateManager
        runtime_manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc"
        )
        
        # 3. Find start node from graph
        start_node_id = graph_manager._find_start_node_id()
        assert start_node_id == "start"
        
        # 4. Get node definition from graph
        start_node_def = graph_manager.nodes[start_node_id]
        start_node_data = start_node_def.get("data", {})
        
        # 5. Start node using runtime manager
        exec_node = runtime_manager.start_node(
            node_def_id=start_node_id,
            name=start_node_data.get("title", start_node_id),
            original_node_type=start_node_data.get("type", "unknown"),
        )
        
        assert exec_node.id == "start"
        assert exec_node.status.value == "running"
        
        # 6. Complete node
        output = create_success_output(
            node_id=start_node_id,
            history_summary="Workflow started",
        )
        runtime_manager.complete_node(start_node_id, output)
        
        # 7. Get next node from graph adjacency list
        next_edges = graph_manager.adjacency_list.get(start_node_id, [])
        assert len(next_edges) == 1
        next_node_id = next_edges[0]["target"]
        assert next_node_id == "action_1"
        
        # 8. Execute next node
        next_node_def = graph_manager.nodes[next_node_id]
        next_node_data = next_node_def.get("data", {})
        
        runtime_manager.start_node(
            node_def_id=next_node_id,
            name=next_node_data.get("title", next_node_id),
            original_node_type=next_node_data.get("type", "unknown"),
        )
        
        output = create_success_output(
            node_id=next_node_id,
            history_summary="Completed first action",
            update_variables={"step": 1}
        )
        runtime_manager.complete_node(next_node_id, output)
        
        # 9. Verify state
        assert runtime_manager.state.variables["step"] == 1
        assert len(runtime_manager.get_completed_nodes()) == 2
    
    def test_get_node_info_from_graph(self):
        """Test extracting node information from GraphManager"""
        graph_data = {
            "nodes": [
                {
                    "id": "node_1",
                    "type": "custom",
                    "data": {
                        "type": "computer-use",
                        "title": "Click Button",
                        "description": "Click the submit button"
                    }
                }
            ],
            "edges": []
        }
        
        graph_manager = MockGraphManager(graph_data)
        runtime_manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc"
        )
        
        # Get node info from graph
        node_def = graph_manager.nodes.get("node_1")
        assert node_def is not None
        
        node_data = node_def.get("data", {})
        node_id = node_def.get("id")
        node_type = node_data.get("type")
        node_title = node_data.get("title")
        node_description = node_data.get("description")
        
        assert node_id == "node_1"
        assert node_type == "computer-use"
        assert node_title == "Click Button"
        assert node_description == "Click the submit button"
        
        # Use this info to start node in runtime manager
        exec_node = runtime_manager.start_node(
            node_def_id=node_id,
            name=node_title,
            original_node_type=node_type,
            input_data={"description": node_description}
        )
        
        assert exec_node.id == "node_1"
        assert exec_node.input_data["description"] == "Click the submit button"
    
    def test_loop_execution_with_graph(self):
        """Test loop execution using both GraphManager and RuntimeStateManager"""
        graph_data = {
            "nodes": [
                {
                    "id": "start",
                    "type": "custom",
                    "data": {"type": "start", "title": "Start"}
                },
                {
                    "id": "loop_1",
                    "type": "custom",
                    "data": {"type": "loop", "title": "Process Items"}
                },
                {
                    "id": "action_inside_loop",
                    "type": "custom",
                    "data": {"type": "computer-use", "title": "Process Item"}
                },
                {
                    "id": "end",
                    "type": "custom",
                    "data": {"type": "end", "title": "End"}
                }
            ],
            "edges": [
                {"source": "start", "target": "loop_1"},
                {"source": "loop_1", "target": "action_inside_loop"},
                {"source": "action_inside_loop", "target": "loop_1"},  # Loop back
                {"source": "loop_1", "target": "end"}
            ]
        }
        
        graph_manager = MockGraphManager(graph_data)
        runtime_manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc"
        )
        
        # Start workflow
        start_node_id = graph_manager._find_start_node_id()
        start_node_def = graph_manager.nodes[start_node_id]
        start_node_data = start_node_def.get("data", {})
        
        runtime_manager.start_node(
            node_def_id=start_node_id,
            name=start_node_data.get("title"),
            original_node_type=start_node_data.get("type"),
        )
        runtime_manager.complete_node(
            start_node_id,
            create_success_output(start_node_id, history_summary="Started")
        )
        
        # Start loop (from graph)
        loop_node_id = "loop_1"
        loop_node_def = graph_manager.nodes[loop_node_id]
        loop_node_data = loop_node_def.get("data", {})
        
        loop_exec_node = runtime_manager.start_node(
            node_def_id=loop_node_id,
            name=loop_node_data.get("title"),
            original_node_type=loop_node_data.get("type"),
        )
        
        assert runtime_manager.is_in_loop()
        
        # First iteration
        iteration_1 = runtime_manager.start_loop_iteration(loop_node_id)
        assert iteration_1.name == "Iteration 1"
        
        # Execute action inside loop
        action_node_id = "action_inside_loop"
        action_node_def = graph_manager.nodes[action_node_id]
        action_node_data = action_node_def.get("data", {})
        
        exec_action_node = runtime_manager.start_node(
            node_def_id=action_node_id,
            name=action_node_data.get("title"),
            original_node_type=action_node_data.get("type"),
            parent_id=loop_node_id
        )
        
        # Use the actual runtime ID generated by start_node
        runtime_manager.complete_node(
            exec_action_node.id,
            create_success_output(
                exec_action_node.id,
                history_summary="Processed item 1"
            )
        )
        
        runtime_manager.complete_loop_iteration(loop_node_id, "Item 1 done")
        
        # Verify iteration count
        assert runtime_manager.get_current_iteration(loop_node_id) == 1
        
        # Generate views
        ai_md = AIMarkdownTransformer(runtime_manager.state).transform()
        frontend_json = FrontendTransformer(runtime_manager.state).get_full_state()
        
        assert "Iteration 1:" in ai_md
        assert len(frontend_json["executionTree"]) == 2  # start + loop
    
    def test_if_else_branching_with_graph(self):
        """Test if-else branching using graph and runtime state"""
        graph_data = {
            "nodes": [
                {
                    "id": "start",
                    "type": "custom",
                    "data": {"type": "start", "title": "Start"}
                },
                {
                    "id": "if_1",
                    "type": "custom",
                    "data": {"type": "if-else", "title": "Check Condition"}
                },
                {
                    "id": "branch_a",
                    "type": "custom",
                    "data": {"type": "computer-use", "title": "Branch A"}
                },
                {
                    "id": "branch_b",
                    "type": "custom",
                    "data": {"type": "computer-use", "title": "Branch B"}
                },
                {
                    "id": "end",
                    "type": "custom",
                    "data": {"type": "end", "title": "End"}
                }
            ],
            "edges": [
                {"source": "start", "target": "if_1"},
                {"source": "if_1", "target": "branch_a", "data": {"condition": "true"}},
                {"source": "if_1", "target": "branch_b", "data": {"condition": "false"}},
                {"source": "branch_a", "target": "end"},
                {"source": "branch_b", "target": "end"}
            ]
        }
        
        graph_manager = MockGraphManager(graph_data)
        runtime_manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc"
        )
        
        # Execute start
        start_node_id = graph_manager._find_start_node_id()
        start_node_def = graph_manager.nodes[start_node_id]
        runtime_manager.start_node(
            node_def_id=start_node_id,
            name=start_node_def["data"]["title"],
            original_node_type=start_node_def["data"]["type"],
        )
        runtime_manager.complete_node(
            start_node_id,
            create_success_output(start_node_id, history_summary="Started")
        )
        
        # Execute if-else (simulate choosing branch A)
        if_node_id = "if_1"
        if_node_def = graph_manager.nodes[if_node_id]
        runtime_manager.start_node(
            node_def_id=if_node_id,
            name=if_node_def["data"]["title"],
            original_node_type=if_node_def["data"]["type"],
        )
        
        # Complete if-else with chosen branch
        output = create_success_output(
            node_id=if_node_id,
            history_summary="Chose branch A",
            chosen_branch_id="branch_a"
        )
        runtime_manager.complete_node(if_node_id, output)
        
        # Get chosen branch from graph
        chosen_branch_id = "branch_a"
        skipped_branch_id = "branch_b"
        
        # Execute chosen branch
        branch_a_def = graph_manager.nodes[chosen_branch_id]
        runtime_manager.start_node(
            node_def_id=chosen_branch_id,
            name=branch_a_def["data"]["title"],
            original_node_type=branch_a_def["data"]["type"],
        )
        runtime_manager.complete_node(
            chosen_branch_id,
            create_success_output(chosen_branch_id, history_summary="Executed branch A")
        )
        
        # Skip other branch
        branch_b_def = graph_manager.nodes[skipped_branch_id]
        runtime_manager.skip_node(
            node_def_id=skipped_branch_id,
            name=branch_b_def["data"]["title"],
            original_node_type=branch_b_def["data"]["type"],
            reason="Branch A was selected"
        )
        
        # Verify
        completed_nodes = runtime_manager.get_completed_nodes()
        completed_ids = [n.id for n in completed_nodes]
        assert "start" in completed_ids
        assert "if_1" in completed_ids
        assert "branch_a" in completed_ids
        
        skipped_nodes = [n for n in runtime_manager.state.get_all_nodes() if n.status.value == "skipped"]
        assert len(skipped_nodes) == 1
        assert skipped_nodes[0].id == "branch_b"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
