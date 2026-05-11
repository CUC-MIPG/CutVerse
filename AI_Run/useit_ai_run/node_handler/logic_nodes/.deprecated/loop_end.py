from typing import Dict, Optional
from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler


class LoopEndNodeHandler(BaseNodeHandler):
    """Handler for loop-end node, decides whether to exit the loop."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def handle(
        self,
        planner,
        current_node: Dict,
        current_state: Dict,
        screenshot_path: Optional[str] = None,
        query: Optional[str] = None,
        history_md: Optional[str] = None,
        **kwargs
    ) -> Dict:
        node_id = self._get_node_id(current_node)
        node_title = self._get_node_title(current_node)
        parent_loop_id = current_node.get('parentId')
        
        self.planner = planner
        self._log_info(f"Executing Loop-End Node: {node_id} - {node_title} (Overall Query: {query})")

        # Get loop node information
        loop_node = self.graph_manager.get_milestone_by_id(parent_loop_id)
        loop_node_data = loop_node.get('data', {})
        max_loop_iterations = loop_node_data.get('max_iteration', 5)
        
        # Initialize loop state on the first visit
        if 'iteration' not in current_state:
            current_state['iteration'] = 0
            current_state['loop_id'] = parent_loop_id # Store parent loop id
            
        # Get iteration plan from node_states to determine if we should continue based on subtasks
        iteration_plan = self._get_iteration_plan(parent_loop_id)
        current_iteration = current_state.get('iteration', 0)
        
        # Determine loop continuation based purely on subtask completion
        should_continue = self._should_continue_based_on_subtasks(
            iteration_plan, current_iteration, max_loop_iterations
        )
        
        if should_continue:
            # Continue loop - increment iteration for next cycle
            return self._build_loop_continue_result(
                current_node,
                current_state,
                iteration_plan,
                current_iteration
            )
        else:
            # Exit loop - all subtasks completed or max iterations reached
            return self._build_loop_exit_result(
                current_node,
                current_state,
                iteration_plan,
                current_iteration,
                "All planned subtasks have been completed" if iteration_plan else f"Maximum iterations ({max_loop_iterations}) reached"
            )

    def _get_iteration_plan(self, parent_loop_id: str) -> list:
        """Get iteration plan from flow processor node_states."""
        if not hasattr(self, 'flow_processor') or not parent_loop_id:
            return []
        
        # Try to get iteration plan from node_states
        node_states = getattr(self.flow_processor, 'node_states', {})
        if not node_states:
            return []
            
        loop_state = node_states.get(parent_loop_id, {})
        
        # Check multiple possible keys for iteration plan
        iteration_plan = (
            loop_state.get("iteration_plan") or 
            loop_state.get(f"{parent_loop_id}_iteration_plan") or
            []
        )
        
        return iteration_plan if isinstance(iteration_plan, list) else []
    
    def _should_continue_based_on_subtasks(self, iteration_plan: list, current_iteration: int, max_loop_iterations: int) -> bool:
        """Determine if loop should continue based on subtask completion."""
        if not iteration_plan:
            # No iteration plan available, fall back to max_iterations
            return current_iteration < max_loop_iterations
        
        # If we have an iteration plan, check if there are more subtasks to execute
        return current_iteration < len(iteration_plan)
    
    def _build_loop_continue_result(self, current_node: Dict, current_state: Dict, iteration_plan: list, current_iteration: int) -> Dict:
        """Build result for continuing the loop."""
        node_id = self._get_node_id(current_node)
        
        # Update loop state in node_states
        parent_loop_id = current_node.get('parentId')
        if hasattr(self, 'flow_processor') and parent_loop_id:
            node_states = getattr(self.flow_processor, 'node_states', {})
            if parent_loop_id in node_states:
                # Increment subtask index for next iteration
                node_states[parent_loop_id]['current_subtask_index'] = current_iteration + 1
                # Update parent loop's iteration count to reflect completion
                node_states[parent_loop_id]['iteration'] = current_iteration + 1
                self._log_info(f"Updated loop {parent_loop_id}: current_subtask_index={current_iteration + 1}, iteration={current_iteration + 1}")
            else:
                # Initialize loop state if not exists
                node_states[parent_loop_id] = {
                    'current_subtask_index': current_iteration + 1,
                    'iteration': current_iteration + 1
                }
                self._log_info(f"Initialized loop {parent_loop_id} state: iteration={current_iteration + 1}")
        
        if iteration_plan:
            total_subtasks = len(iteration_plan)
            remaining_subtasks = total_subtasks - (current_iteration + 1)
            subtask_info = f" (Subtask {current_iteration + 1}/{total_subtasks} completed, {remaining_subtasks} remaining)"
            
            # Get current subtask name if available
            current_subtask_name = ""
            if current_iteration < len(iteration_plan):
                current_subtask_name = f" Current subtask completed: '{iteration_plan[current_iteration]}'"
        else:
            subtask_info = f" (Iteration {current_iteration + 1} completed)"
            current_subtask_name = ""
            
        observation_text = f"Loop iteration completed{subtask_info}.{current_subtask_name}"
        reasoning_text = f"Continuing loop as there are more subtasks to complete."
        action_text = f"Continuing loop for next iteration{subtask_info}."
        
        node_completion_summary = f"Loop continuing: {action_text}"

        self._log_info(f"Loop-end node {node_id}: {action_text}")

        return self.build_success_result({
            "Observation": observation_text,
            "Reasoning": reasoning_text,
            "Action": action_text,
            "is_node_completed": True,
            "current_state": current_state,
            "break_loop": False,
            "node_completion_summary": node_completion_summary,
            "token_usage": {}
        })

    def _build_loop_exit_result(self, current_node: Dict, current_state: Dict, iteration_plan: list, current_iteration: int, reason: str) -> Dict:
        """Build result for automatic loop exit."""
        node_id = self._get_node_id(current_node)
        
        if iteration_plan:
            subtask_info = f" (Completed {len(iteration_plan)} subtasks)"
        else:
            subtask_info = f" (Completed {current_iteration} iterations)"
            
        observation_text = f"Loop completed successfully{subtask_info}."
        reasoning_text = reason
        action_text = f"Exiting loop after completing all planned tasks{subtask_info}."
        
        # Record final completion status in node_states
        if hasattr(self, 'flow_processor'):
            node_states = getattr(self.flow_processor, 'node_states', {})
            parent_loop_id = current_node.get('parentId')
            if parent_loop_id:
                if parent_loop_id not in node_states:
                    node_states[parent_loop_id] = {}
                
                if iteration_plan:
                    # All subtasks completed
                    node_states[parent_loop_id]['current_subtask_index'] = len(iteration_plan)
                    node_states[parent_loop_id]['iteration'] = len(iteration_plan)
                    self._log_info(f"Loop {parent_loop_id} completed: all {len(iteration_plan)} subtasks finished")
                else:
                    # Max iterations reached
                    node_states[parent_loop_id]['iteration'] = current_iteration + 1
                    self._log_info(f"Loop {parent_loop_id} completed: {current_iteration + 1} iterations finished")
        
        node_completion_summary = f"Loop completed: {action_text}"

        self._log_info(f"Loop-end node {node_id}: {action_text}")

        return self.build_success_result({
            "Observation": observation_text,
            "Reasoning": reasoning_text,
            "Action": action_text,
            "is_node_completed": True,
            "current_state": current_state,
            "break_loop": True,
            "node_completion_summary": node_completion_summary,
            "token_usage": {}
        })
