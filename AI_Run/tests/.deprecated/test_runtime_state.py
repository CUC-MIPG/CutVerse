"""
Unit Tests for Runtime State Management

Tests for:
- ExecutionNode creation and serialization
- WorkflowRuntimeState management
- RuntimeStateManager node lifecycle
- AIMarkdownTransformer output
- FrontendTransformer output
- NodeOutputProtocol conversion
"""

import pytest
import time
from typing import Dict, Any

# Import from runtime module
from useit_ai_run.runtime import (
    NodeStatus,
    ExecutionNodeType,
    ExecutionNode,
    WorkflowRuntimeState,
    RuntimeStateManager,
    NodeOutputProtocol,
    AIMarkdownTransformer,
    FrontendTransformer,
)
from useit_ai_run.runtime.protocols import create_success_output, create_error_output


class TestExecutionNode:
    """Tests for ExecutionNode dataclass"""
    
    def test_creation(self):
        """Test basic node creation"""
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test Node",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
        )
        
        assert node.id == "node_1"
        assert node.name == "Test Node"
        assert node.status == NodeStatus.PENDING
        assert node.type == ExecutionNodeType.ACTION
    
    def test_to_dict(self):
        """Test serialization to dictionary"""
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test Node",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
            status=NodeStatus.SUCCESS,
            history_summary="Completed successfully",
        )
        
        result = node.to_dict()
        
        assert result["id"] == "node_1"
        assert result["status"] == "success"
        assert result["historySummary"] == "Completed successfully"
    
    def test_from_dict(self):
        """Test deserialization from dictionary"""
        data = {
            "id": "node_1",
            "nodeDefId": "node_1",
            "name": "Test Node",
            "type": "action",
            "originalNodeType": "computer-use",
            "status": "success",
            "children": [],
        }
        
        node = ExecutionNode.from_dict(data)
        
        assert node.id == "node_1"
        assert node.status == NodeStatus.SUCCESS
        assert node.type == ExecutionNodeType.ACTION
    
    def test_nested_children(self):
        """Test node with children"""
        parent = ExecutionNode(
            id="loop_1",
            node_def_id="loop_1",
            name="Loop",
            type=ExecutionNodeType.LOOP_CONTAINER,
            original_node_type="loop",
        )
        
        child = ExecutionNode(
            id="action_1",
            node_def_id="action_1",
            name="Action",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
            parent_id="loop_1",
        )
        
        parent.children.append(child)
        
        result = parent.to_dict()
        assert len(result["children"]) == 1
        assert result["children"][0]["id"] == "action_1"


class TestWorkflowRuntimeState:
    """Tests for WorkflowRuntimeState"""
    
    def test_creation(self):
        """Test state creation"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        assert state.workflow_id == "wf_001"
        assert state.run_id == "run_abc"
        assert state.status == "running"
        assert state.variables == {}
        assert state.execution_tree == []
    
    def test_node_registration(self):
        """Test node registration and lookup"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test",
            type=ExecutionNodeType.ACTION,
            original_node_type="test",
        )
        
        state.execution_tree.append(node)
        state.register_node(node)
        
        assert state.get_node("node_1") == node
        assert state.get_node("nonexistent") is None
    
    def test_variables(self):
        """Test variables blackboard"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
            variables={"key1": "value1"},
        )
        
        assert state.variables["key1"] == "value1"
        
        state.variables["key2"] = "value2"
        assert state.variables["key2"] == "value2"
    
    def test_serialization(self):
        """Test to_dict and from_dict"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
            variables={"count": 5},
        )
        
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test",
            type=ExecutionNodeType.ACTION,
            original_node_type="test",
            status=NodeStatus.SUCCESS,
        )
        state.execution_tree.append(node)
        state.register_node(node)
        
        # Serialize
        data = state.to_dict()
        
        assert data["workflowId"] == "wf_001"
        assert data["variables"]["count"] == 5
        assert len(data["executionTree"]) == 1
        
        # Deserialize
        restored = WorkflowRuntimeState.from_dict(data)
        
        assert restored.workflow_id == "wf_001"
        assert restored.variables["count"] == 5
        assert restored.get_node("node_1") is not None


class TestRuntimeStateManager:
    """Tests for RuntimeStateManager"""
    
    def test_start_node(self):
        """Test starting a node"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        node = manager.start_node(
            node_def_id="node_1",
            name="Test Node",
            original_node_type="computer-use",
        )
        
        assert node.id == "node_1"
        assert node.status == NodeStatus.RUNNING
        assert node.start_time is not None
        assert manager.state.current_node_id == "node_1"
    
    def test_complete_node(self):
        """Test completing a node"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        manager.start_node("node_1", "Test Node", "computer-use")
        
        output = NodeOutputProtocol(
            node_id="node_1",
            status="success",
            history_summary="Completed successfully",
            update_variables={"result": 42},
        )
        
        node = manager.complete_node("node_1", output)
        
        assert node.status == NodeStatus.SUCCESS
        assert node.history_summary == "Completed successfully"
        assert node.end_time is not None
        assert manager.state.variables["result"] == 42
    
    def test_skip_node(self):
        """Test skipping a node"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        node = manager.skip_node(
            node_def_id="branch_b",
            name="Skipped Branch",
            original_node_type="computer-use",
            reason="Branch A selected",
        )
        
        assert node.status == NodeStatus.SKIPPED
        assert node.history_summary == "Branch A selected"
    
    def test_loop_iterations(self):
        """Test loop iteration management"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        # Start loop container
        loop = manager.start_node("loop_1", "My Loop", "loop")
        assert loop.type == ExecutionNodeType.LOOP_CONTAINER
        assert manager.is_in_loop()
        
        # Start first iteration
        iter1 = manager.start_loop_iteration("loop_1")
        assert iter1.type == ExecutionNodeType.LOOP_ITERATION
        assert iter1.name == "Iteration 1"
        
        # Complete iteration
        manager.complete_loop_iteration("loop_1", "Processed item 1")
        
        # Start second iteration
        iter2 = manager.start_loop_iteration("loop_1")
        assert iter2.name == "Iteration 2"
        
        # Check iteration count
        assert manager.get_current_iteration("loop_1") == 2
    
    def test_loop_context(self):
        """Test loop context retrieval"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        # Not in loop initially
        assert manager.get_loop_context() is None
        
        # Start loop
        manager.start_node("loop_1", "My Loop", "loop")
        
        context = manager.get_loop_context()
        assert context is not None
        assert context["loop_id"] == "loop_1"
        assert context["in_loop"] is True
    
    def test_persistence(self):
        """Test save and load"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        manager.start_node("node_1", "Test", "computer-use")
        manager.set_variable("key", "value")
        
        # Serialize
        data = manager.to_dict()
        
        # Restore
        restored = RuntimeStateManager.from_dict(data)
        
        assert restored.state.workflow_id == "wf_001"
        assert restored.state.variables["key"] == "value"


class TestNodeOutputProtocol:
    """Tests for NodeOutputProtocol"""
    
    def test_from_handler_result(self):
        """Test conversion from handler_result format"""
        handler_result = {
            "processed_node_id": "node_1",
            "status": "success",
            "Observation": "Screen shows login form",
            "Reasoning": "Need to enter credentials",
            "Action": "Click on username field",
            "node_completion_summary": "Logged in successfully",
            "current_state": {"logged_in": True},
            "token_usage": {"total_tokens": 100},
        }
        
        output = NodeOutputProtocol.from_handler_result(handler_result)
        
        assert output.node_id == "node_1"
        assert output.status == "success"
        assert output.history_summary == "Logged in successfully"
        assert output.update_variables["logged_in"] is True
    
    def test_to_handler_result(self):
        """Test conversion back to handler_result format"""
        output = NodeOutputProtocol(
            node_id="node_1",
            status="success",
            history_summary="Done",
            output_data={"observation": "Test"},
            update_variables={"key": "value"},
        )
        
        result = output.to_handler_result()
        
        assert result["processed_node_id"] == "node_1"
        assert result["status"] == "success"
        assert result["current_state"]["key"] == "value"
    
    def test_helper_functions(self):
        """Test create_success_output and create_error_output"""
        success = create_success_output(
            node_id="node_1",
            history_summary="Completed",
            update_variables={"done": True},
        )
        
        assert success.status == "success"
        assert success.history_summary == "Completed"
        
        error = create_error_output(
            node_id="node_2",
            error_message="Something went wrong",
        )
        
        assert error.status == "failed"
        assert error.error_message == "Something went wrong"


class TestAIMarkdownTransformer:
    """Tests for AIMarkdownTransformer"""
    
    def test_empty_state(self):
        """Test with empty state"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        transformer = AIMarkdownTransformer(state)
        md = transformer.transform()
        
        assert "# Context" in md
        assert "## Variables" in md
        assert "## Current Plan" in md
    
    def test_with_nodes(self):
        """Test with completed and running nodes"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
            variables={"user": "John"},
        )
        
        # Add completed node
        completed = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Login",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
            status=NodeStatus.SUCCESS,
            history_summary="Logged in successfully",
        )
        state.execution_tree.append(completed)
        state.register_node(completed)
        
        # Add running node
        running = ExecutionNode(
            id="node_2",
            node_def_id="node_2",
            name="Submit Form",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
            status=NodeStatus.RUNNING,
        )
        state.execution_tree.append(running)
        state.register_node(running)
        state.current_node_id = "node_2"
        
        transformer = AIMarkdownTransformer(state)
        md = transformer.transform()
        
        assert "user: John" in md
        assert "[x] Login" in md
        assert "**Submit Form**" in md
        assert "(Current)" in md
    
    def test_skip_skipped_nodes(self):
        """Test that skipped nodes are not shown"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        skipped = ExecutionNode(
            id="skipped_1",
            node_def_id="skipped_1",
            name="Skipped Branch",
            type=ExecutionNodeType.ACTION,
            original_node_type="computer-use",
            status=NodeStatus.SKIPPED,
        )
        state.execution_tree.append(skipped)
        state.register_node(skipped)
        
        transformer = AIMarkdownTransformer(state)
        md = transformer.transform()
        
        assert "Skipped Branch" not in md
    
    def test_loop_folding(self):
        """Test loop iteration folding"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        # Create loop with iterations
        loop = ExecutionNode(
            id="loop_1",
            node_def_id="loop_1",
            name="Process Items",
            type=ExecutionNodeType.LOOP_CONTAINER,
            original_node_type="loop",
            status=NodeStatus.RUNNING,
        )
        
        # Completed iteration
        iter1 = ExecutionNode(
            id="loop_1_iteration_0",
            node_def_id="loop_1",
            name="Iteration 1",
            type=ExecutionNodeType.LOOP_ITERATION,
            original_node_type="loop-iteration",
            status=NodeStatus.SUCCESS,
            history_summary="Processed item A",
            parent_id="loop_1",
        )
        loop.children.append(iter1)
        
        # Current iteration
        iter2 = ExecutionNode(
            id="loop_1_iteration_1",
            node_def_id="loop_1",
            name="Iteration 2",
            type=ExecutionNodeType.LOOP_ITERATION,
            original_node_type="loop-iteration",
            status=NodeStatus.RUNNING,
            parent_id="loop_1",
        )
        loop.children.append(iter2)
        
        state.execution_tree.append(loop)
        state.register_node(loop)
        state.register_node(iter1)
        state.register_node(iter2)
        
        transformer = AIMarkdownTransformer(state)
        md = transformer.transform()
        
        # Check that old iteration is summarized
        assert "Iteration 1: Processed item A" in md
        # Check that current iteration is expanded
        assert "**Iteration 2**" in md
        assert "(Current)" in md


class TestFrontendTransformer:
    """Tests for FrontendTransformer"""
    
    def test_get_full_state(self):
        """Test full state output"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
            variables={"count": 5},
        )
        
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test",
            type=ExecutionNodeType.ACTION,
            original_node_type="test",
        )
        state.execution_tree.append(node)
        state.register_node(node)
        
        transformer = FrontendTransformer(state)
        result = transformer.get_full_state()
        
        assert result["workflowId"] == "wf_001"
        assert result["variables"]["count"] == 5
        assert len(result["executionTree"]) == 1
    
    def test_get_node_update(self):
        """Test single node update"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        node = ExecutionNode(
            id="node_1",
            node_def_id="node_1",
            name="Test",
            type=ExecutionNodeType.ACTION,
            original_node_type="test",
            status=NodeStatus.RUNNING,
        )
        state.execution_tree.append(node)
        state.register_node(node)
        
        transformer = FrontendTransformer(state)
        update = transformer.get_node_update("node_1")
        
        assert update["type"] == "node_update"
        assert update["payload"]["nodeId"] == "node_1"
    
    def test_get_progress_summary(self):
        """Test progress summary"""
        state = WorkflowRuntimeState(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        # Add nodes with different statuses
        for status, count in [(NodeStatus.SUCCESS, 3), (NodeStatus.RUNNING, 1), (NodeStatus.PENDING, 2)]:
            for i in range(count):
                node = ExecutionNode(
                    id=f"{status.value}_{i}",
                    node_def_id=f"{status.value}_{i}",
                    name=f"Node {status.value} {i}",
                    type=ExecutionNodeType.ACTION,
                    original_node_type="test",
                    status=status,
                )
                state.execution_tree.append(node)
                state.register_node(node)
        
        transformer = FrontendTransformer(state)
        summary = transformer.get_progress_summary()
        
        assert summary["payload"]["totalNodes"] == 6
        assert summary["payload"]["completedNodes"] == 3
        assert summary["payload"]["runningNodes"] == 1
        assert summary["payload"]["pendingNodes"] == 2
        assert summary["payload"]["progressPercent"] == 50.0


# Integration test
class TestIntegration:
    """Integration tests for the full workflow"""
    
    def test_full_workflow_with_loop(self):
        """Test complete workflow with loop"""
        manager = RuntimeStateManager(
            workflow_id="wf_001",
            run_id="run_abc",
        )
        
        # Start node
        manager.start_node("start", "Start", "start")
        manager.complete_node("start", create_success_output(
            node_id="start",
            history_summary="Workflow started",
        ))
        
        # Loop
        manager.start_node("loop_1", "Process Items", "loop")
        
        # Iteration 1
        manager.start_loop_iteration("loop_1")
        manager.start_node("action_1", "Process Item", "computer-use", parent_id="loop_1")
        manager.complete_node("action_1_iter_0", create_success_output(
            node_id="action_1_iter_0",
            history_summary="Processed item 1",
        ))
        manager.complete_loop_iteration("loop_1", "Item 1 done")
        
        # Iteration 2
        manager.start_loop_iteration("loop_1")
        manager.start_node("action_1", "Process Item", "computer-use", parent_id="loop_1")
        
        # Check state
        assert manager.get_current_iteration("loop_1") == 2
        assert len(manager.get_completed_nodes()) == 2  # start + action_1_iter_0
        
        # Generate views
        ai_md = AIMarkdownTransformer(manager.state).transform()
        frontend_json = FrontendTransformer(manager.state).get_full_state()
        
        assert "Iteration 1:" in ai_md  # Folded
        assert "**Iteration 2**" in ai_md  # Current, expanded
        assert len(frontend_json["executionTree"]) == 2  # start + loop


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
