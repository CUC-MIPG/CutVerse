"""
Test FlowProcessor

测试 FlowProcessor 的核心功能：
1. 基本工作流执行（启动、推进、完成）
2. 与 RuntimeStateManager 的集成
3. 路由逻辑（顺序、if-else、循环）
4. 状态持久化
5. Action 记录功能
"""

import pytest
import json
import tempfile
import os
from pathlib import Path
from typing import Dict, Any, Optional, List

from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.runtime.protocols import create_success_output, create_error_output


# ==================== Mock GraphManager ====================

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
    
    def get_milestone_by_id(self, node_id: str) -> Optional[Dict]:
        """Get node by ID"""
        return self.nodes.get(node_id)
    
    def get_ordered_nodes(self) -> List[Dict]:
        """Get ordered list of nodes"""
        return list(self.nodes.values())


# ==================== Test Fixtures ====================

@pytest.fixture
def simple_linear_graph():
    """Simple linear workflow: start -> action -> end
    
    注意：flow_processor.py 使用 node_dict.get("type") 获取节点类型，
    所以节点类型需要放在顶层的 "type" 字段中。
    """
    return {
        "nodes": [
            {
                "id": "start_1",
                "type": "start",  # 节点类型在顶层
                "data": {"name": "Start Node"}
            },
            {
                "id": "action_1",
                "type": "computer-use",
                "data": {"name": "Click Button"}
            },
            {
                "id": "end_1",
                "type": "end",
                "data": {"name": "End Node"}
            }
        ],
        "edges": [
            {"source": "start_1", "target": "action_1"},
            {"source": "action_1", "target": "end_1"}
        ]
    }


@pytest.fixture
def if_else_graph():
    """If-else branching workflow"""
    return {
        "nodes": [
            {
                "id": "start_1",
                "type": "start",
                "data": {"name": "Start"}
            },
            {
                "id": "if_else_1",
                "type": "if-else",
                "data": {"name": "Check Condition"}
            },
            {
                "id": "branch_a",
                "type": "computer-use",
                "data": {"name": "Branch A Action"}
            },
            {
                "id": "branch_b",
                "type": "computer-use",
                "data": {"name": "Branch B Action"}
            },
            {
                "id": "end_1",
                "type": "end",
                "data": {"name": "End"}
            }
        ],
        "edges": [
            {"source": "start_1", "target": "if_else_1"},
            {"source": "if_else_1", "target": "branch_a", "sourceHandle": "handle_a"},
            {"source": "if_else_1", "target": "branch_b", "sourceHandle": "handle_b"},
            {"source": "branch_a", "target": "end_1"},
            {"source": "branch_b", "target": "end_1"}
        ]
    }


@pytest.fixture
def loop_graph():
    """Loop workflow with loop-start and loop-end"""
    return {
        "nodes": [
            {
                "id": "start_1",
                "type": "start",
                "data": {"name": "Start"}
            },
            {
                "id": "loop_1",
                "type": "loop",
                "data": {
                    "name": "Process Loop",
                    "max_iterations": 3,
                    "start_node_id": "loop_start_1"
                }
            },
            {
                "id": "loop_start_1",
                "type": "loop-start",
                "parentId": "loop_1",
                "data": {"name": "Loop Start"}
            },
            {
                "id": "action_in_loop",
                "type": "computer-use",
                "parentId": "loop_1",
                "data": {"name": "Process Item"}
            },
            {
                "id": "loop_end_1",
                "type": "loop-end",
                "parentId": "loop_1",
                "data": {"name": "Loop End", "loop_id": "loop_1"}
            },
            {
                "id": "end_1",
                "type": "end",
                "data": {"name": "End"}
            }
        ],
        "edges": [
            {"source": "start_1", "target": "loop_1"},
            {"source": "loop_start_1", "target": "action_in_loop"},
            {"source": "action_in_loop", "target": "loop_end_1"},
            {"source": "loop_1", "target": "end_1"}
        ]
    }


# ==================== Test Classes ====================

class TestFlowProcessorBasic:
    """Basic FlowProcessor functionality tests"""
    
    def test_initialization(self, simple_linear_graph):
        """Test FlowProcessor initialization"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow",
            task_id="test_task_001"
        )
        
        assert fp.workflow_id == "test_workflow"
        assert fp.task_id == "test_task_001"
        assert fp.active_node_id is None
        assert fp.runtime_state is not None
    
    def test_auto_generate_task_id(self, simple_linear_graph):
        """Test auto-generation of task_id"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        assert fp.task_id is not None
        assert len(fp.task_id) > 0
    
    def test_start_procedure(self, simple_linear_graph):
        """Test starting a workflow procedure"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        node_id, node_dict = fp.start_procedure()
        
        assert node_id == "start_1"
        assert node_dict is not None
        assert node_dict["type"] == "start"  # type is at top level
        assert fp.active_node_id == "start_1"
    
    def test_start_procedure_with_specific_node(self, simple_linear_graph):
        """Test starting from a specific node"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        node_id, node_dict = fp.start_procedure(start_node_id="action_1")
        
        assert node_id == "action_1"
        assert fp.active_node_id == "action_1"
    
    def test_get_active_node_details(self, simple_linear_graph):
        """Test getting active node details"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        # Before starting
        node_id, node_dict, node_state = fp.get_active_node_details()
        assert node_id is None
        
        # After starting
        fp.start_procedure()
        node_id, node_dict, node_state = fp.get_active_node_details()
        
        assert node_id == "start_1"
        assert node_dict is not None
        assert node_state is not None


class TestFlowProcessorLinearExecution:
    """Test linear workflow execution"""
    
    def test_complete_linear_workflow(self, simple_linear_graph):
        """Test executing a complete linear workflow"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        # Start workflow
        fp.start_procedure()
        
        # Complete start node
        handler_result = {
            "is_node_completed": True,
            "action_summary": "Workflow started"
        }
        next_id, next_dict, next_state = fp.process_node_result_and_advance(handler_result)
        
        assert next_id == "action_1"
        assert fp.active_node_id == "action_1"
        
        # Complete action node
        handler_result = {
            "is_node_completed": True,
            "action_summary": "Clicked button"
        }
        next_id, next_dict, next_state = fp.process_node_result_and_advance(handler_result)
        
        assert next_id == "end_1"
        
        # Complete end node
        handler_result = {
            "is_node_completed": True,
            "action_summary": "Workflow completed"
        }
        next_id, next_dict, next_state = fp.process_node_result_and_advance(handler_result)
        
        assert next_id is None  # Workflow completed
        assert fp.runtime_state.state.status == "completed"
    
    def test_execution_history(self, simple_linear_graph):
        """Test execution history tracking"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Complete start node
        fp.process_node_result_and_advance({
            "is_node_completed": True,
            "node_completion_summary": "Started"
        })
        
        # Check execution history
        history = fp.execution_history
        assert len(history) >= 1
        assert history[0]["node_id"] == "start_1"


class TestFlowProcessorIfElse:
    """Test if-else branching logic"""
    
    def test_if_else_branch_selection(self, if_else_graph):
        """Test if-else branch selection"""
        graph_manager = MockGraphManager(if_else_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Complete start node
        fp.process_node_result_and_advance({
            "is_node_completed": True,
            "action_summary": "Started"
        })
        
        assert fp.active_node_id == "if_else_1"
        
        # Complete if-else with branch A selected
        handler_result = {
            "is_node_completed": True,
            "chosen_branch_id": "handle_a",
            "action_summary": "Chose branch A"
        }
        next_id, _, _ = fp.process_node_result_and_advance(handler_result)
        
        assert next_id == "branch_a"
    
    def test_if_else_branch_b_selection(self, if_else_graph):
        """Test selecting branch B"""
        graph_manager = MockGraphManager(if_else_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        # Select branch B
        handler_result = {
            "is_node_completed": True,
            "chosen_branch_id": "handle_b"
        }
        next_id, _, _ = fp.process_node_result_and_advance(handler_result)
        
        assert next_id == "branch_b"


class TestFlowProcessorLoop:
    """Test loop execution logic"""
    
    def test_loop_start(self, loop_graph):
        """Test entering a loop"""
        graph_manager = MockGraphManager(loop_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Complete start node -> should go to loop
        next_id, _, _ = fp.process_node_result_and_advance({
            "is_node_completed": True
        })
        
        assert next_id == "loop_1"
    
    def test_loop_enters_start_node(self, loop_graph):
        """Test that loop enters its start_node_id when not breaking"""
        graph_manager = MockGraphManager(loop_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Go to loop
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        # Complete loop node (not breaking) - should go to loop_start_1
        next_id, _, _ = fp.process_node_result_and_advance({
            "is_node_completed": True,
            "break_loop": False  # Explicitly not breaking
        })
        
        assert next_id == "loop_start_1"
    
    def test_loop_break_from_loop_node(self, loop_graph):
        """Test breaking from loop node directly"""
        graph_manager = MockGraphManager(loop_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Go to loop
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        # Break from loop node directly (e.g., max iterations reached)
        next_id, _, _ = fp.process_node_result_and_advance({
            "is_node_completed": True,
            "break_loop": True
        })
        
        assert next_id == "end_1"
    
    def test_loop_iteration_tracking(self, loop_graph):
        """Test loop iteration counter"""
        graph_manager = MockGraphManager(loop_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Go to loop
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        # Check initial iteration counter
        iteration = fp.runtime_state.get_current_iteration("loop_1")
        assert iteration == 0  # Not started yet
        
        # Enter loop (go to loop_start)
        fp.process_node_result_and_advance({
            "is_node_completed": True,
            "break_loop": False
        })
        
        # After entering loop, iteration should be tracked
        # (The actual increment happens in start_loop_iteration)


class TestFlowProcessorRuntimeStateIntegration:
    """Test integration with RuntimeStateManager"""
    
    def test_runtime_state_access(self, simple_linear_graph):
        """Test accessing RuntimeStateManager"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        assert fp.runtime_state is not None
        assert fp.runtime_state.state.workflow_id == "test_workflow"
    
    def test_node_states_proxy(self, simple_linear_graph):
        """Test node_states proxy for backward compatibility"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Access node_states (backward compatible)
        node_state = fp.node_states.get("start_1", {})
        assert isinstance(node_state, dict)
    
    def test_record_action(self, simple_linear_graph):
        """Test recording actions"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Record an action
        action = fp.record_action(
            observation="Saw a button",
            reasoning="Need to click it",
            action_type="click",
            action_params={"x": 100, "y": 200},
            action_target="Submit button"
        )
        
        assert action is not None
        assert action.action_type == "click"
        assert action.observation == "Saw a button"
    
    def test_complete_action(self, simple_linear_graph):
        """Test completing an action"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Record and complete an action
        fp.record_action(
            action_type="click",
            action_target="Button"
        )
        
        action = fp.complete_action(
            status="success",
            result_observation="Button clicked successfully"
        )
        
        assert action is not None
        assert action.status.value == "success"
    
    def test_get_action_history(self, simple_linear_graph):
        """Test getting action history"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Record multiple actions
        fp.record_action(action_type="click", action_target="Button 1")
        fp.complete_action(status="success")
        
        fp.record_action(action_type="type", action_target="Input field")
        fp.complete_action(status="success")
        
        # Get history
        history = fp.get_action_history()
        
        assert len(history) == 2
        # Note: to_dict() returns camelCase keys
        assert history[0]["actionType"] == "click"
        assert history[1]["actionType"] == "type"


class TestFlowProcessorPersistence:
    """Test state persistence"""
    
    def test_save_state(self, simple_linear_graph):
        """Test saving state to file"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "state.json")
            
            success = fp.save_state(file_path)
            
            assert success
            assert os.path.exists(file_path)
            
            # Verify content
            with open(file_path, "r") as f:
                data = json.load(f)
            
            assert "state" in data
            # Note: to_dict() returns camelCase keys
            assert data["state"]["workflowId"] == "test_workflow"
    
    def test_load_state(self, simple_linear_graph):
        """Test loading state from file"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow",
            task_id="original_task"
        )
        
        fp.start_procedure()
        fp.process_node_result_and_advance({"is_node_completed": True})
        
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "state.json")
            fp.save_state(file_path)
            
            # Load into new FlowProcessor
            loaded_fp = FlowProcessor.load_state(file_path, graph_manager)
            
            assert loaded_fp is not None
            assert loaded_fp.workflow_id == "test_workflow"
            assert loaded_fp.task_id == "original_task"
            assert loaded_fp.active_node_id == "action_1"


class TestFlowProcessorVariables:
    """Test global variables management"""
    
    def test_current_state_updates_internal_state(self, simple_linear_graph):
        """Test that current_state updates node's internal_state (not global variables)"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Complete with current_state - this updates node's internal_state
        handler_result = {
            "is_node_completed": True,
            "current_state": {
                "user_name": "John",
                "step_count": 1
            }
        }
        fp.process_node_result_and_advance(handler_result)
        
        # current_state goes to node's internal_state, not global variables
        # Check that global variables are NOT updated by current_state
        variables = fp.runtime_state.get_variables()
        assert variables.get("user_name") is None  # Not in global variables
        
        # The internal_state is updated on the completed node
        # (Note: after advancing, start_1 is completed)
    
    def test_set_variable_directly(self, simple_linear_graph):
        """Test setting variables directly"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.runtime_state.set_variable("custom_var", "custom_value")
        
        assert fp.runtime_state.get_variables()["custom_var"] == "custom_value"
    
    def test_update_variables_via_runtime_state(self, simple_linear_graph):
        """Test updating global variables via runtime_state"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Update variables directly via runtime_state
        fp.runtime_state.update_variables({
            "user_name": "John",
            "step_count": 1
        })
        
        # Check variables
        variables = fp.runtime_state.get_variables()
        assert variables.get("user_name") == "John"
        assert variables.get("step_count") == 1


class TestFlowProcessorEdgeCases:
    """Test edge cases and error handling"""
    
    def test_process_without_active_node(self, simple_linear_graph):
        """Test processing when no active node"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        # Don't start procedure
        result = fp.process_node_result_and_advance({"is_node_completed": True})
        
        assert result == (None, None, None)
    
    def test_empty_graph(self):
        """Test with empty graph"""
        graph_manager = MockGraphManager({"nodes": [], "edges": []})
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        node_id, node_dict = fp.start_procedure()
        
        assert node_id is None
        assert node_dict is None
    
    def test_explicit_next_node_id(self, simple_linear_graph):
        """Test explicit next_node_id in handler result"""
        graph_manager = MockGraphManager(simple_linear_graph)
        fp = FlowProcessor(
            graph_manager=graph_manager,
            workflow_id="test_workflow"
        )
        
        fp.start_procedure()
        
        # Skip to end directly
        handler_result = {
            "is_node_completed": True,
            "next_node_id": "end_1"
        }
        next_id, _, _ = fp.process_node_result_and_advance(handler_result)
        
        assert next_id == "end_1"


# ==================== Run Tests ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
