from typing import Dict, Any, List
from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.utils.logger_utils import LoggerUtils


class MarkdownLineBuilder:
    """
    A class dedicated to building markdown lines for different node types and states.
    Separates the markdown generation logic from the main history manager.
    """
    
    def __init__(self, logger: LoggerUtils):
        self.logger = logger
    
    def _get_actual_node_type(self, node_info: Dict) -> str:
        """Gets the actual node type from data.type (since outer type is usually 'custom')."""
        outer_type = node_info.get("type")
        data_type = node_info.get("data", {}).get("type")
        
        # Special handling for non-custom outer types
        if outer_type in ["custom-loop-start", "custom-simple"]:
            return data_type or outer_type
        
        # For most nodes, the real type is in data.type
        return data_type or outer_type or "unknown"

    def _format_iteration_plan_summary(self, markdown_parts: List[str], summary: str, indent: str, loop_id: str, flow_processor) -> bool:
        """
        Try to parse iteration plan from summary and format it nicely.
        Returns True if successfully formatted, False otherwise.
        """
        try:
            # Check if the summary contains iteration plan information
            if "subtasks for the loop:" not in summary:
                return False
            
            # Get iteration plan and current status from flow_processor
            iteration_plan = []
            current_subtask_index = 0
            
            if flow_processor and hasattr(flow_processor, 'node_states'):
                loop_node_states = flow_processor.node_states.get(loop_id, {})
                iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                current_subtask_index = loop_node_states.get("current_subtask_index", 0)
            
            # If we couldn't get iteration plan from flow_processor, try to parse from summary
            if not iteration_plan:
                # Try to extract the plan from the summary text
                lines = summary.split('\n')
                for line in lines:
                    if line.strip().startswith('[') and line.strip().endswith(']'):
                        # This looks like the iteration plan line
                        try:
                            # Remove quotes and brackets, split by comma
                            plan_text = line.strip()[1:-1]  # Remove [ and ]
                            if plan_text.startswith("'") and plan_text.endswith("'"):
                                # Single item in quotes
                                iteration_plan = [plan_text[1:-1]]
                            else:
                                # Multiple items, need to parse properly
                                import ast
                                iteration_plan = ast.literal_eval(line.strip())
                        except:
                            # If parsing fails, split by comma and clean up
                            items = plan_text.split("',")
                            iteration_plan = [item.strip().strip("'\"") for item in items]
                        break
            
            if not iteration_plan:
                return False
                
            # Format the iteration plan with status indicators
            markdown_parts.append(f"{indent}   - Iteration Plan ({len(iteration_plan)} subtasks):")
            
            for i, subtask in enumerate(iteration_plan):
                if i < current_subtask_index:
                    status = "(Done)"
                elif i == current_subtask_index:
                    status = "(Processing)"
                else:
                    status = "(To Be Done)"
                    
                markdown_parts.append(f"{indent}      {i+1}. {subtask} {status}")
            
            return True
            
        except Exception as e:
            # If anything goes wrong, return False to use fallback
            return False

    def _get_clean_node_title(self, node_info: Dict, flow_processor=None) -> str:
        """Gets a clean node title, showing meaningful names for different node types."""
        actual_type = self._get_actual_node_type(node_info)
        node_title = node_info.get("data", {}).get("title") or node_info.get("title")
        node_desc = node_info.get("data", {}).get("desc") or node_info.get("data", {}).get("description")
        
        # For computer-use nodes, try to get real_purpose first, then fall back to description
        if actual_type == "computer-use":
            # Try to get real_purpose from flow_processor.node_states first
            real_purpose = None
            if flow_processor and hasattr(flow_processor, 'node_states'):
                node_id = node_info.get("id")
                node_state = flow_processor.node_states.get(node_id, {})
                real_purpose = node_state.get("real_purpose")
            
            # Return real_purpose if available, otherwise use original description
            if real_purpose and real_purpose.strip():
                return real_purpose.strip()
            elif node_desc and node_desc.strip():
                return node_desc.strip()
        
        # For loop nodes, show condition if available
        if actual_type == "loop":
            condition = node_info.get("data", {}).get("condition")
            if condition and condition.strip():
                return f"Loop ({condition.strip()})"
            return "Loop"
        
        # For if-else nodes, show condition if available
        if actual_type == "if-else":
            condition = node_info.get("data", {}).get("condition")
            if condition and condition.strip():
                return f"Branch ({condition.strip()})"
            return "Conditional Branch"
        
        # For other nodes, prefer title over type
        if node_title and node_title.strip():
            title = node_title.strip()
            # If the title contains multiple path levels, take only the last part
            if "." in title:
                parts = title.split(".")
                return parts[-1]  # Take only the last part
            return title
        
        # Fallback to actual type with nice formatting
        type_mapping = {
            "start": "Start",
            "end": "End", 
            "loop-start": "Loop Start",
            "loop-end": "Loop End",
            "computer-use": "GUI Milestone",
            "web-search": "Web Search",
            "llm": "LLM",
            "mcp": "MCP",
            "human-in-the-loop": "Human In The Loop",
            "if-else": "Conditional Branch",
            "knowledge_gathering": "Knowledge Gathering",
        }
        return type_mapping.get(actual_type, actual_type.title())

    def _get_completed_node_data(self, node_id: str, completed_nodes_data: Dict) -> Dict:
        """Helper to get completed node data, handling both old and new iteration-based formats."""
        if node_id not in completed_nodes_data:
            return {}
        
        node_data = completed_nodes_data[node_id]
        
        # Check if this is the new iteration-based format
        if "iterations" in node_data:
            # New format - get latest iteration data
            latest_iteration = node_data.get("latest_iteration", 0)
            iteration_key = str(latest_iteration)
            iteration_data = node_data["iterations"].get(iteration_key, {})
            
            # Merge iteration data with base data for compatibility
            result = {
                "summary": iteration_data.get("summary", ""),
                "action_history": iteration_data.get("action_history", []),
                "node_type": node_data.get("node_type", ""),
                "loop_context": {
                    "iteration_number": latest_iteration,
                    "total_completions": node_data.get("total_completions", 1),
                    "loop_id": node_data.get("loop_context", {}).get("loop_id")
                }
            }
            
            # Add any extra data from the iteration
            for key, value in iteration_data.items():
                if key not in ["summary", "action_history", "iteration_number"]:
                    result[key] = value
                    
            return result
        else:
            # Old format - return as is
            return node_data

    # ===============================
    # CURRENT NODE LINE BUILDERS
    # ===============================
    
    def add_current_loop_lines(self, markdown_parts: List[str], node_info: Dict, flow_processor: FlowProcessor, session_progress: Dict = None):
        """Adds detailed lines for current loop container nodes."""
        node_id = node_info.get("id")
        node_data = node_info.get("data", {})
        actual_type = self._get_actual_node_type(node_info)
        clean_title = self._get_clean_node_title(node_info)

        # Initialize current_iteration with fallback
        current_iteration = 0
        
        if session_progress:
            current_iteration_context = session_progress.get("current_iteration_context", {})
            if current_iteration_context:
                if current_iteration_context.get("loop_id") == node_id:
                    current_iteration = current_iteration_context.get("iteration_number", 0)
                else:
                    current_iteration = flow_processor.node_states.get(node_id, {}).get("iteration", 0)
            else:
                current_iteration = flow_processor.node_states.get(node_id, {}).get("iteration", 0)
        else:
            # Fallback to node_states if no session_progress
            current_iteration = flow_processor.node_states.get(node_id, {}).get("iteration", 0)
        
        # Get iteration plan from node_states to determine actual max_iterations
        node_states = flow_processor.node_states.get(node_id, {})
        iteration_plan = node_states.get("iteration_plan") or node_states.get(f"{node_id}_iteration_plan", [])
        
        # Use iteration plan length as max_iterations if available, otherwise fallback to config
        if iteration_plan:
            max_iterations = len(iteration_plan)
        else:
            max_iterations = node_data.get("max_iteration", node_data.get("max_iterations", 5))
            
        markdown_parts.append(f"## [{actual_type}-{node_id}] - {clean_title} - Current Objective (Iteration: {current_iteration + 1}/{max_iterations})")
        
        # Show detailed subtask plan if available
        if iteration_plan:
            markdown_parts.append(f"   - Iteration Plan ({len(iteration_plan)} subtasks):")
            current_subtask_index = node_states.get("current_subtask_index", current_iteration)
            
            for i, subtask in enumerate(iteration_plan):
                if i < current_subtask_index:
                    status = "(Done)"
                elif i == current_subtask_index:
                    status = "(Processing)"
                else:
                    status = "(To Be Done)"
                    
                markdown_parts.append(f"      {i+1}. {subtask} {status}")
        
        # Add loop condition if available
        loop_condition = node_data.get("condition")
        if loop_condition and loop_condition.strip():
            markdown_parts.append(f"   - Break Condition: {loop_condition.strip()}")
        else:
            markdown_parts.append(f"   - Break Condition: Max iterations ({max_iterations})")
        
        # Add loop description if different from condition
        loop_description = node_data.get("desc") or node_data.get("description")
        if loop_description and loop_description.strip() and loop_description != loop_condition:
            markdown_parts.append(f"   - Description: {loop_description.strip()}")

    def add_current_loop_start_lines(self, markdown_parts: List[str], node_info: Dict, flow_processor: FlowProcessor, session_progress: Dict = None):
        """Adds detailed lines for current loop-start nodes."""
        node_id = node_info.get("id")
        node_data = node_info.get("data", {})
        actual_type = self._get_actual_node_type(node_info)
        clean_title = self._get_clean_node_title(node_info)
        indent = "   " if node_info.get("parentId") else ""
        
        # Get loop information from parent
        loop_id = node_data.get("loop_id") or node_info.get("parentId")
        current_iteration = 0
        max_iterations = 1

        if loop_id:
            loop_info = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            
            # Get iteration plan from node_states to determine actual max_iterations
            loop_node_states = flow_processor.node_states.get(loop_id, {})
            iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
            
            # Use iteration plan length as max_iterations if available
            if iteration_plan:
                max_iterations = len(iteration_plan)
            else:
                max_iterations = loop_info.get("data", {}).get("max_iteration", 1)
                
            # Get current iteration from session progress if available
            current_iteration_context = session_progress.get("current_iteration_context") if session_progress else None
            if current_iteration_context and current_iteration_context.get("loop_id") == loop_id:
                current_iteration = current_iteration_context["iteration_number"]

        markdown_parts.append(f"{indent}## [{actual_type}-{node_id}] - {clean_title} - Current Objective (Iteration: {current_iteration + 1}/{max_iterations})")
        markdown_parts.append(f"{indent}   - Action: Starting iteration {current_iteration + 1}")

    def add_current_loop_end_lines(self, markdown_parts: List[str], node_info: Dict, flow_processor: FlowProcessor, session_progress: Dict = None):
        """Adds detailed lines for current loop-end nodes."""
        node_id = node_info.get("id")
        node_data = node_info.get("data", {})
        actual_type = self._get_actual_node_type(node_info)
        clean_title = self._get_clean_node_title(node_info)
        indent = "   " if node_info.get("parentId") else ""
        
        # Add loop context information
        loop_id = node_data.get("loop_id") or node_info.get("parentId")
        current_iteration = 0
        max_iterations = 5
        
        if loop_id:
            loop_info = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            
            # Get iteration plan from node_states to determine actual max_iterations
            loop_node_states = flow_processor.node_states.get(loop_id, {})
            iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
            
            # Use iteration plan length as max_iterations if available
            if iteration_plan:
                max_iterations = len(iteration_plan)
            else:
                max_iterations = loop_info.get("data", {}).get("max_iteration", 5)
            
            # Get current iteration from session progress if available
            current_iteration_context = session_progress.get("current_iteration_context") if session_progress else None
            if current_iteration_context and current_iteration_context.get("loop_id") == loop_id:
                current_iteration = current_iteration_context["iteration_number"]
            else:
                loop_state = flow_processor.node_states.get(loop_id, {})
                current_iteration = loop_state.get("iteration", 0)

        markdown_parts.append(f"{indent}## [{actual_type}-{node_id}] - {clean_title} - Current Objective (Iteration: {current_iteration + 1}/{max_iterations})")
        
        # Add break condition information if available
        if loop_id:
            loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            if loop_node:
                loop_condition = loop_node.get("data", {}).get("condition")
                if loop_condition:
                    markdown_parts.append(f"{indent}   - Evaluating Condition: {loop_condition}")

    def add_current_computer_use_lines(self, markdown_parts: List[str], node_info: Dict, session_progress: Dict, task_id: str, flow_processor=None):
        """Adds detailed lines for current computer-use nodes."""
        node_id = node_info.get("id")
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info, flow_processor)
        header = f"{indent}## [computer-use] - {clean_title}"
        markdown_parts.append(f"{header} - Current Objective")
        node_data = node_info.get("data", {})
        
        # Try to get real_purpose from flow_processor.node_states first, fall back to description
        description = node_data.get("description") or node_data.get("desc")
        real_purpose = None
        
        # Extract real_purpose from flow_processor.node_states if available
        if flow_processor and hasattr(flow_processor, 'node_states'):
            node_state = flow_processor.node_states.get(node_id, {})
            real_purpose = node_state.get("real_purpose")
        
        # Note: Objective description is already included in the title via _get_clean_node_title
        # No need to duplicate it here
        
        # Show current actions taken from session progress - only current iteration
        current_action_history = session_progress.get("current_action_history", {}) if session_progress else {}
        
        # Check if we're in a loop context and get current iteration actions
        current_iteration_context = session_progress.get("current_iteration_context") if session_progress else None
        if current_iteration_context and current_iteration_context.get("loop_id"):
            # We're in a loop - get actions from current iteration only
            current_iteration = current_iteration_context.get("iteration_number", 0)
            iteration_key = f"{node_id}_iter_{current_iteration}"
            current_node_actions = current_action_history.get(iteration_key, [])
        else:
            # Not in a loop - get regular node actions
            current_node_actions = current_action_history.get(node_id, [])
        
        if current_node_actions:
            markdown_parts.append(f"{indent}   - Actions Taken So Far:")
            for idx, action_summary in enumerate(current_node_actions):
                markdown_parts.append(f"{indent}     - Step {idx + 1}: {action_summary}")

    def add_loop_computer_use_comprehensive_history(self, markdown_parts: List[str], node_info: Dict, 
                                                   session_progress: Dict, task_id: str, flow_processor=None):
        """
        Adds comprehensive history for computer-use nodes in loops, showing all completed iterations
        and the current iteration. This solves the issue where previous iteration history gets overwritten.
        """
        node_id = node_info.get("id")
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info, flow_processor)
        
        # Get completed node data to check if we have historical iterations
        completed_nodes = session_progress.get("completed_nodes", {}) if session_progress else {}
        completed_node_data = completed_nodes.get(node_id, {})
        
        # Get current iteration context
        current_iteration_context = session_progress.get("current_iteration_context") if session_progress else None
        current_iteration = current_iteration_context.get("iteration_number", 0) if current_iteration_context else 0
        
        # Check if this node has iteration history (indicating it's been completed multiple times in a loop)
        has_iteration_history = "iterations" in completed_node_data and completed_node_data["iterations"]
        
        if has_iteration_history:
            # This is a loop node with historical iterations - show comprehensive history including current
            loop_context = completed_node_data.get("loop_context", {})
            loop_id = loop_context.get('loop_id') or node_info.get('parentId')
            
            # Get max iterations for display
            max_iterations = None
            if loop_id and flow_processor:
                loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
                if loop_node:
                    loop_node_states = flow_processor.node_states.get(loop_id, {})
                    iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                    if iteration_plan:
                        max_iterations = len(iteration_plan)
                    else:
                        loop_data = loop_node.get("data", {})
                        max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))
            
            # Main header
            markdown_parts.append(f"{indent}## [computer-use] - {clean_title} - Loop Progress")

            # Show all completed iterations
            iterations = completed_node_data["iterations"]
            
            for iter_num_str, iter_data in sorted(iterations.items(), key=lambda x: int(x[0])):
                iter_num = int(iter_num_str)
                iter_summary = iter_data.get("summary", "No summary available")
                iter_actions = iter_data.get("action_history", [])
                
                if max_iterations:
                    iter_header = f"Iteration {iter_num + 1}/{max_iterations} - Completed"
                else:
                    iter_header = f"Iteration {iter_num + 1} - Completed"
                    
                markdown_parts.append(f"{indent}   ### {iter_header}")
                markdown_parts.append(f"{indent}     - Summary: {iter_summary}")
                
                if iter_actions:
                    markdown_parts.append(f"{indent}     - Actions Taken:")
                    for idx, action_summary in enumerate(iter_actions):
                        markdown_parts.append(f"{indent}       - Step {idx + 1}: {action_summary}")
                markdown_parts.append("")  # Add spacing between iterations
            
            # Show current iteration if there's one in progress
            current_action_history = session_progress.get("current_action_history", {}) if session_progress else {}
            if current_iteration_context and current_iteration_context.get("loop_id"):
                iteration_key = f"{node_id}_iter_{current_iteration}"
                current_node_actions = current_action_history.get(iteration_key, [])
                
                if current_node_actions or current_iteration >= len(iterations):
                    # Only show current iteration if it has actions or is a new iteration
                    if max_iterations:
                        current_iter_header = f"Iteration {current_iteration + 1}/{max_iterations} - In Progress"
                    else:
                        current_iter_header = f"Iteration {current_iteration + 1} - In Progress"
                        
                    markdown_parts.append(f"{indent}   ### {current_iter_header}")
                    
                    if current_node_actions:
                        markdown_parts.append(f"{indent}     - Actions Taken So Far:")
                        for idx, action_summary in enumerate(current_node_actions):
                            markdown_parts.append(f"{indent}       - Step {idx + 1}: {action_summary}")
                    else:
                        markdown_parts.append(f"{indent}     - Starting iteration...")
        else:
            # This is either a non-loop node or the first time processing this loop node
            header = f"{indent}## [computer-use] - {clean_title}"
            markdown_parts.append(f"{header} - Current Objective")

            # Show current actions
            current_action_history = session_progress.get("current_action_history", {}) if session_progress else {}
            if current_iteration_context and current_iteration_context.get("loop_id"):
                iteration_key = f"{node_id}_iter_{current_iteration}"
                current_node_actions = current_action_history.get(iteration_key, [])
            else:
                current_node_actions = current_action_history.get(node_id, [])
            
            if current_node_actions:
                markdown_parts.append(f"{indent}   - Actions Taken So Far:")
                for idx, action_summary in enumerate(current_node_actions):
                    markdown_parts.append(f"{indent}     - Step {idx + 1}: {action_summary}")

    def add_current_if_else_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds detailed lines for current if-else nodes."""
        node_id = node_info.get("id")
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [if-else] - {clean_title}"
        markdown_parts.append(f"{header} - Current Objective")
        node_data = node_info.get("data", {})
        condition = node_data.get("condition")
        if condition:
            markdown_parts.append(f"{indent}   - If Condition to Evaluate: {condition}")

    def add_current_generic_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds a basic header for current generic nodes."""
        actual_type = self._get_actual_node_type(node_info)
        node_id = node_info.get("id")
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [{actual_type}] - {clean_title}"
        markdown_parts.append(f"{header} - Current Objective")

    # -------------------------------
    # Current: functional node helpers
    # -------------------------------

    def add_current_llm_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds current lines for LLM nodes using knowledge-gathering format."""
        self.add_current_knowledge_gathering_lines(markdown_parts, node_info)

    def add_current_web_search_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds current lines for Web Search nodes using knowledge-gathering format."""
        self.add_current_knowledge_gathering_lines(markdown_parts, node_info)

    def add_current_knowledge_gathering_lines(self, markdown_parts: List[str], node_info: Dict):
        """Unified current lines for knowledge-gathering (LLM/Web Search) nodes."""
        node_id = node_info.get("id")
        indent = "   " if node_info.get("parentId") else ""
        # Compose explicit title: knowledge_gathering(web-search) or knowledge_gathering(LLM)
        actual_type = self._get_actual_node_type(node_info)
        display_title = f"Knowledge Gathering ({actual_type})"
        header = f"{indent}## [{actual_type}] - {display_title}"
        markdown_parts.append(f"{header} - Current Objective")

    def add_current_mcp_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds simple current lines for MCP functional nodes."""
        self.add_current_generic_lines(markdown_parts, node_info)

    def add_current_hitl_lines(self, markdown_parts: List[str], node_info: Dict):
        """Adds simple current lines for Human-In-The-Loop functional nodes."""
        self.add_current_generic_lines(markdown_parts, node_info)

    # ===============================
    # COMPLETED NODE LINE BUILDERS
    # ===============================

    def add_completed_if_else_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Adds concise summary for completed if-else nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        
        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary", "Node completed.")
            loop_context = node_data.get("loop_context")
            if loop_context:
                # Get max_iterations from the parent loop node configuration
                loop_id = loop_context.get('loop_id') or node_info.get('parentId')
                max_iterations = None  # No default for if-else since it might not be in a loop
                if loop_id:
                    loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
                    if loop_node:
                        # Get iteration plan from node_states to determine actual max_iterations
                        loop_node_states = flow_processor.node_states.get(loop_id, {})
                        iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])

                        if iteration_plan:
                            max_iterations = len(iteration_plan)
                        else:
                            loop_data = loop_node.get("data", {})
                            max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))

                if max_iterations:
                    iteration_info = f" (Iteration: {loop_context['iteration_number'] + 1}/{max_iterations})"
                    header = f"{indent}## [{actual_type}] - {clean_title} - Completed{iteration_info}"
                else:
                    # Fallback to total_completions if no loop found
                    iteration_info = f" (Iteration: {loop_context['iteration_number'] + 1}/{loop_context['total_completions']})"
                    header = f"{indent}## [{actual_type}] - {clean_title} - Completed{iteration_info}"
            else:
                header = f"{indent}## [{actual_type}] - {clean_title} - Completed"
            markdown_parts.append(header)
            markdown_parts.append(f"{indent}   - Summary: {summary}")
        else:
            header = f"{indent}## [{actual_type}] - {clean_title} - Completed"
            markdown_parts.append(header)

    def add_completed_loop_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Adds concise summary for completed loop nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        
        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary", "Node completed.")
            loop_context = node_data.get("loop_context")
            if loop_context:
                # Get max_iterations from the loop node configuration
                loop_id = loop_context.get('loop_id') or node_info.get('id')  # For loop node itself
                max_iterations = 5  # default
                loop_node_states = {}
                iteration_plan = []
                
                if loop_id:
                    loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
                    if loop_node:
                        # Get iteration plan from node_states to determine actual max_iterations
                        loop_node_states = flow_processor.node_states.get(loop_id, {})
                        iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                        
                        if iteration_plan:
                            max_iterations = len(iteration_plan)
                        else:
                            loop_data = loop_node.get("data", {})
                            max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))
                
                # Determine status based on node type and completion context
                if actual_type == "loop":
                    # For loop nodes, check if this is final completion or just planning
                    current_subtask_index = loop_node_states.get("current_subtask_index", 0)
                    
                    if iteration_plan and current_subtask_index >= len(iteration_plan):
                        status = "Fully Completed"
                    else:
                        status = "Planning Completed"
                else:
                    status = "Completed"
                
                iteration_info = f" (Iteration: {loop_context['iteration_number'] + 1}/{max_iterations})"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}{iteration_info}"
            else:
                # For nodes without loop context, determine appropriate status
                status = "Planning Completed" if actual_type == "loop" else "Completed"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}"
            markdown_parts.append(header)
            
            # Try to parse and format iteration plan from summary if available
            loop_id = loop_context.get('loop_id', node_info.get('id')) if loop_context else node_info.get('id')
            if self._format_iteration_plan_summary(markdown_parts, summary, indent, loop_id, flow_processor):
                # Successfully formatted iteration plan
                pass
            else:
                # Fallback to regular summary
                markdown_parts.append(f"{indent}   - Summary: {summary}")
        else:
            header = f"{indent}## [{actual_type}] - {clean_title} - Completed"
            markdown_parts.append(header)

    def add_completed_loop_start_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Adds concise summary for completed loop-start nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        
        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary", "Node completed.")
            loop_context = node_data.get("loop_context")
            if loop_context:
                # Get max_iterations from the parent loop node configuration
                loop_id = loop_context.get('loop_id') or node_info.get('parentId')
                max_iterations = 5  # default
                if loop_id:
                    loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
                    if loop_node:
                        # Get iteration plan from node_states to determine actual max_iterations
                        loop_node_states = flow_processor.node_states.get(loop_id, {})
                        iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                        
                        if iteration_plan:
                            max_iterations = len(iteration_plan)
                        else:
                            loop_data = loop_node.get("data", {})
                            max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))
                
                # Use more specific status for loop-start nodes
                status = "Iteration Started"
                iteration_info = f" (Iteration: {loop_context['iteration_number'] + 1}/{max_iterations})"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}{iteration_info}"
            else:
                status = "Iteration Started"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}"
            markdown_parts.append(header)
            
            # For loop-start nodes, also show which subtask was being executed
            if loop_context:
                loop_id = loop_context.get('loop_id') or node_info.get('parentId')
                if loop_id:
                    loop_node_states = flow_processor.node_states.get(loop_id, {})
                    iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                    iteration_num = loop_context['iteration_number']
                    
                    if iteration_plan and iteration_num < len(iteration_plan):
                        current_subtask = iteration_plan[iteration_num]
                        markdown_parts.append(f"{indent}   - Executed Subtask: {current_subtask}")
            
            markdown_parts.append(f"{indent}   - Summary: {summary}")
        else:
            header = f"{indent}## [{actual_type}] - {clean_title} - Completed"
            markdown_parts.append(header)

    def add_completed_loop_end_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Adds concise summary for completed loop-end nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        
        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary", "Node completed.")
            loop_context = node_data.get("loop_context")
            if loop_context:
                # Get max_iterations from the parent loop node configuration
                loop_id = loop_context.get('loop_id') or node_info.get('parentId')
                max_iterations = 5  # default
                if loop_id:
                    loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
                    if loop_node:
                        # Get iteration plan from node_states to determine actual max_iterations
                        loop_node_states = flow_processor.node_states.get(loop_id, {})
                        iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                        
                        if iteration_plan:
                            max_iterations = len(iteration_plan)
                        else:
                            loop_data = loop_node.get("data", {})
                            max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))
                
                raw_iteration = loop_context['iteration_number']
                if raw_iteration >= max_iterations:
                    display_iteration = max_iterations
                else:
                    display_iteration = raw_iteration + 1
                iteration_info = f" (Iteration: {display_iteration}/{max_iterations})"
                
                # Use more specific status for loop-end nodes
                status = "Iteration Completed"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}{iteration_info}"
            else:
                status = "Iteration Completed"
                header = f"{indent}## [{actual_type}] - {clean_title} - {status}"
            markdown_parts.append(header)
            markdown_parts.append(f"{indent}   - Summary: {summary}")
        else:
            header = f"{indent}## [{actual_type}] - {clean_title} - Completed"
            markdown_parts.append(header)

    def add_completed_computer_uses_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Adds comprehensive iteration-aware summary for completed computer-use nodes."""
        node_id = node_info['id']
        
        # Get raw node data (not processed through _get_completed_node_data)
        raw_node_data = completed_nodes_data.get(node_id)
        if not raw_node_data:
            indent = "   " if node_info.get("parentId") else ""
            clean_title = self._get_clean_node_title(node_info, flow_processor)
            header = f"{indent}## [computer-use] - {clean_title} - Completed"
            markdown_parts.append(header)
            return
            
        # Check if this node has iteration-based structure (raw data check)
        if "iterations" in raw_node_data:
            # Node was executed in a loop - show comprehensive iteration history
            self._add_completed_computer_use_with_iterations(markdown_parts, node_info, raw_node_data, flow_processor)
        else:
            # Regular single execution node - use processed data
            processed_node_data = self._get_completed_node_data(node_id, completed_nodes_data)
            self._add_completed_computer_use_single(markdown_parts, node_info, processed_node_data, flow_processor)
    
    def _add_completed_computer_use_single(self, markdown_parts: List[str], node_info: Dict, node_data: Dict, flow_processor: FlowProcessor):
        """Handle single execution computer-use (not in loop)."""
        indent = "   " if node_info.get("parentId") else ""

        # Use original instruction from node_data (not clean_title which may use real_purpose)
        original_instruction = node_info.get("data", {}).get("description") or node_info.get("data", {}).get("desc") or "GUI Milestone"
        header = f"{indent}## [computer-use] - {original_instruction} - Completed"
        markdown_parts.append(header)

        # Only show summary (which already includes a summary of the steps taken)
        summary = node_data.get("summary", "Node completed.")
        markdown_parts.append(f"{indent}   - Summary: {summary}")
    
    def _add_completed_computer_use_with_iterations(self, markdown_parts: List[str], node_info: Dict, node_data: Dict, flow_processor: FlowProcessor):
        """Handle computer-use that was executed multiple times in a loop."""
        indent = "   " if node_info.get("parentId") else ""

        # Use original instruction from node_data (not clean_title which may use real_purpose)
        original_instruction = node_info.get("data", {}).get("description") or node_info.get("data", {}).get("desc") or "GUI Milestone"

        # Get loop context for max iterations calculation
        loop_context = node_data.get("loop_context", {})
        loop_id = loop_context.get('loop_id') or node_info.get('parentId')
        max_iterations = None

        if loop_id and flow_processor:
            loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            if loop_node:
                loop_node_states = flow_processor.node_states.get(loop_id, {})
                iteration_plan = loop_node_states.get("iteration_plan") or loop_node_states.get(f"{loop_id}_iteration_plan", [])
                if iteration_plan:
                    max_iterations = len(iteration_plan)
                else:
                    loop_data = loop_node.get("data", {})
                    max_iterations = loop_data.get("max_iteration", loop_data.get("max_iterations", 5))

        total_completions = node_data.get("total_completions", 1)
        latest_iteration = node_data.get("latest_iteration", 0)

        # Main header with total completion count - use original instruction
        if max_iterations:
            header = f"{indent}## [computer-use] - {original_instruction} - Completed (All {total_completions} iterations)"
        else:
            header = f"{indent}## [computer-use] - {original_instruction} - Completed ({total_completions} times)"
        markdown_parts.append(header)

        # Show each iteration's summary (without detailed action steps)
        iterations = node_data.get("iterations", {})
        for iteration_key in sorted(iterations.keys(), key=lambda x: int(x)):
            iteration_data = iterations[iteration_key]
            iteration_number = iteration_data.get("iteration_number", int(iteration_key))

            if max_iterations:
                iter_header = f"{indent}   ### Iteration {iteration_number + 1}/{max_iterations} - Completed"
            else:
                iter_header = f"{indent}   ### Iteration {iteration_number + 1} - Completed"
            markdown_parts.append(iter_header)

            # Only show summary for this iteration (summary already includes what was done)
            iteration_summary = iteration_data.get("summary", "Iteration completed.")
            markdown_parts.append(f"{indent}     - Summary: {iteration_summary}")

            markdown_parts.append("")  # Empty line between iterations

    def add_completed_web_search_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, flow_processor: FlowProcessor):
        """Completed lines for Web Search via knowledge-gathering format."""
        self.add_completed_knowledge_gathering_lines(markdown_parts, node_info, completed_nodes_data)

    def add_completed_llm_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict):
        """Completed lines for LLM via knowledge-gathering format."""
        self.add_completed_knowledge_gathering_lines(markdown_parts, node_info, completed_nodes_data)

    def add_completed_knowledge_gathering_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict):
        """Unified completed lines for knowledge-gathering (LLM/Web Search) nodes.

        Displays as a shared 'knowledge_gathering' type and uses 'Collected Knowledge'
        instead of 'Summary'.
        """
        indent = "   " if node_info.get("parentId") else ""
        # Compose explicit title: knowledge_gathering(web-search) or knowledge_gathering(LLM)
        actual_type = self._get_actual_node_type(node_info)
        display_title = f"Knowledge Gathered ({actual_type})"
        header = f"{indent}## [{actual_type}-{node_info['id']}] - {display_title} - Completed"
        markdown_parts.append(header)

        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            collected = node_data.get("summary") or node_data.get("node_completion_summary") or ""
            if collected:
                markdown_parts.append(f"{indent}   - Collected Knowledge: {collected}")

    def add_completed_mcp_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict):
        """Adds concise summary for completed MCP nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [{actual_type}-{node_info['id']}] - {clean_title} - Completed"
        markdown_parts.append(header)

        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary") or node_data.get("node_completion_summary") or node_data.get("completion_summary") or "Node completed."
            markdown_parts.append(f"{indent}   - Summary: {summary}")

    def add_completed_hitl_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict):
        """Adds concise summary for completed Human-In-The-Loop nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [{actual_type}-{node_info['id']}] - {clean_title} - Completed"
        markdown_parts.append(header)

        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary") or node_data.get("node_completion_summary") or "Node completed."
            markdown_parts.append(f"{indent}   - Summary: {summary}")
    
    
    def add_completed_tools_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict):
        """Adds concise summary lines for tools completed nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [{actual_type}-{node_info['id']}] - {clean_title} - Completed"
        markdown_parts.append(header)

        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data:
            summary = node_data.get("summary", "Node completed.")
            # Special formatting for tools nodes
            tool_name = node_data.get("tool_name")
            markdown_parts.append(f"{indent}   - Tool Used: {tool_name}")
            markdown_parts.append(f"{indent}   - Outcome: {summary}")

                
                
    def add_completed_generic_lines(self, markdown_parts: List[str], node_info: Dict, completed_nodes_data: Dict, append_summary: bool = True):
        """Adds concise summary lines for generic completed nodes."""
        actual_type = self._get_actual_node_type(node_info)
        indent = "   " if node_info.get("parentId") else ""
        clean_title = self._get_clean_node_title(node_info)
        header = f"{indent}## [{actual_type}-{node_info['id']}] - {clean_title} - Completed"
        markdown_parts.append(header)

        node_data = self._get_completed_node_data(node_info['id'], completed_nodes_data)
        if node_data and append_summary:
            summary = node_data.get("summary", "Node completed.")
            markdown_parts.append(f"{indent}   - Summary: {summary}")
                
