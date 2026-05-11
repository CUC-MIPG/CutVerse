import json
from typing import Dict, List, Optional
from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.prompt_templates.renderer import render_template
from useit_ai_run.llm_utils import MessageBuilder


class LoopNodeHandler(BaseNodeHandler):
    """Handler for processing loop nodes - the parent container for loop iterations."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    async def handle(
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
        current_node_type = current_node.get('data', {}).get('type', current_node.get('type'))

        self.planner = planner
        self._log_info(
            f"Executing Loop Iteration Plan Node with LLM: {node_id} - {node_title} (Type: {current_node_type}) (Overall Query: {query})"
        )

        # Determine if this is a loop node or a loop-iteration-plan node
        if current_node_type == 'loop':
            # If this is a loop node, current_node IS the loop node
            loop_node = current_node
            loop_node_data = current_node.get('data', {})
            loop_id = node_id
        else:
            # If this is a loop-iteration-plan node, get the parent loop
            parent_loop_id = current_node.get('parentId')
            loop_node = self.graph_manager.get_milestone_by_id(parent_loop_id) if parent_loop_id else None
            loop_node_data = loop_node.get('data', {}) if loop_node else {}
            loop_id = parent_loop_id

        # Extract loop goal description from the condition field
        loop_goal_description = (
            loop_node_data.get('condition')
            or loop_node_data.get('description')
            or loop_node_data.get('desc')
            or loop_node_data.get('title')
            or (loop_node.get('title') if loop_node else None)
            or "Loop goal not specified."
        )
        
        # Collect descriptions from all computer-use nodes within this loop
        sub_milestone_descriptions = self._collect_loop_milestone_descriptions(loop_id)
        max_loop_iterations = loop_node_data.get('max_iteration')
        if not isinstance(max_loop_iterations, int) or max_loop_iterations <= 0:
            max_loop_iterations = 1

        # Ensure iteration state is initialized
        if 'iteration' not in current_state:
            current_state['iteration'] = 0
        if loop_id and current_state.get('loop_id') is None:
            current_state['loop_id'] = loop_id

        return await self._process_llm_plan(
            current_node,
            current_state,
            screenshot_path,
            loop_goal_description,
            sub_milestone_descriptions,
            max_loop_iterations,
            query,
            history_md,
            loop_id,
        )

    async def _process_llm_plan(
        self,
        current_node: Dict,
        current_state: Dict,
        screenshot_path: Optional[str],
        loop_goal_description: str,
        sub_milestone_descriptions: List[str],
        max_loop_iterations: int,
        query: Optional[str],
        history_md: Optional[str],
        loop_id: Optional[str],
    ) -> Dict:
        """Call LLM to plan per-iteration subtasks and update state."""
        node_id = self._get_node_id(current_node)

        # Render prompts with graceful fallback if templates are missing
        try:
            # Format sub-milestone descriptions for the prompt
            milestone_descriptions_text = ""
            if sub_milestone_descriptions:
                milestone_descriptions_text = "\n".join([
                    f"- {desc}" for desc in sub_milestone_descriptions
                ])
            else:
                milestone_descriptions_text = "No sub-milestone descriptions available."
            
            full_user_prompt = render_template(
                "node_loop_iteration_plan/user_prompt.txt",
                overall_task_context=query,
                history_md=history_md or "No history available.",
                loop_goal_description=loop_goal_description,
                sub_milestone_descriptions=milestone_descriptions_text,
            )
        except Exception as e:
            self._log_warning(
                f"Falling back to inline user prompt for loop iteration plan due to template error: {e}"
            )
            # Format milestone descriptions for fallback prompt
            milestone_descriptions_text = ""
            if sub_milestone_descriptions:
                milestone_descriptions_text = f"\nSub-milestone descriptions:\n" + "\n".join([
                    f"- {desc}" for desc in sub_milestone_descriptions
                ])
            
            full_user_prompt = (
                f"You are planning a loop to achieve the goal.\n"
                f"Goal: {loop_goal_description}.\n"
                f"{milestone_descriptions_text}\n"
                f"Return strict JSON with keys 'Observation', 'Reasoning', and 'IterationPlan' (array of strings for each iteration needed)."
            )

        try:
            system_prompt = render_template("node_loop_iteration_plan/system_prompt.txt")
        except Exception as e:
            self._log_warning(
                f"Falling back to inline system prompt for loop iteration plan due to template error: {e}"
            )
            system_prompt = (
                "You are a precise planner. Output only valid JSON, no extra text."
            )

        # 构建 interleave list 消息
        message_content = [full_user_prompt]
        if screenshot_path:
            message_content.append(screenshot_path)

        # 使用 MessageBuilder 构建统一消息
        messages = MessageBuilder.from_interleave_list(
            message_content,
            system_prompt=system_prompt
        )

        observation_text = ""
        reasoning_text = ""
        action_text = ""
        token_usage = None
        iteration_plan: List[str] = []

        try:
            # 获取 planner 的 llm_client
            llm_client = self.planner.llm_client

            # 非流式调用
            response = await llm_client.call(messages, system_prompt)

            llm_response = response.content
            token_usage = response.token_usage

            if llm_response is None:
                raise ValueError("LLM call returned None")

            response_data = json.loads(llm_response.strip())
            self.logger.log_json(
                response_data, f"loop_iter_plan_{node_id}_response.json", self.logging_dir
            )

            observation_text = response_data.get('Observation', 'No observation provided.')
            reasoning_text = response_data.get('Reasoning', 'No reasoning provided.')

            # Flexible extraction for plan list
            candidate_keys = [
                'IterationPlan', 'IterationSubtasks', 'Plan', 'Subtasks'
            ]
            plan_value = None
            for key in candidate_keys:
                if key in response_data:
                    plan_value = response_data[key]
                    break

            if isinstance(plan_value, list):
                # Normalize items to strings
                for item in plan_value:
                    if isinstance(item, str):
                        iteration_plan.append(item)
                    elif isinstance(item, dict):
                        # Common fields to stringify
                        text = item.get('title') or item.get('task') or item.get('name') or json.dumps(item)
                        iteration_plan.append(str(text))
                    else:
                        iteration_plan.append(str(item))

            elif isinstance(plan_value, str):
                # Split lines if a single string was returned
                lines = [ln.strip(" -\t") for ln in plan_value.splitlines() if ln.strip()]
                iteration_plan.extend(lines)

            # Enforce max iterations
            iteration_plan = iteration_plan[:max_loop_iterations]

            if not iteration_plan:
                raise ValueError("Iteration plan is empty after parsing")

            action_text = f"Planned {len(iteration_plan)} iteration subtasks."
            self._log_info(
                f"LLM planned iteration subtasks for node {node_id}: {iteration_plan}"
            )

        except Exception as e:
            self._log_warning(
                f"Error processing loop iteration plan for node {node_id}: {e}. Falling back to default plan."
            )
            # Fallback: Generic plan items
            iteration_plan = [
                f"Iteration {i + 1}: {loop_goal_description}" for i in range(max_loop_iterations)
            ]
            observation_text = observation_text or "Could not process LLM response properly."
            reasoning_text = (
                f"Error occurred during planning. Defaulted to {max_loop_iterations} generic subtasks. Error: {str(e)}."
            )
            action_text = f"Generated {max_loop_iterations} generic iteration subtasks."

        # Update state with the planned iterations
        updated_state = current_state.copy()
        if loop_id:
            updated_state[f"{loop_id}_iteration_plan"] = iteration_plan
            updated_state[f"{loop_id}_max_iterations"] = max_loop_iterations
            
            # Store iteration plan in flow processor node_states for access by loop_end
            if hasattr(self, 'flow_processor') and self.flow_processor:
                node_states = getattr(self.flow_processor, 'node_states', {})
                if loop_id not in node_states:
                    node_states[loop_id] = {}
                node_states[loop_id]['iteration_plan'] = iteration_plan
                node_states[loop_id]['current_subtask_index'] = 0  # Initialize subtask tracking
                self._log_info(f"Stored iteration plan for loop {loop_id} with {len(iteration_plan)} subtasks")
        else:
            updated_state["iteration_plan"] = iteration_plan
            updated_state["max_iterations"] = max_loop_iterations

        node_completion_summary = (
            f"Prepared iteration plan with {len(iteration_plan)} subtasks for the loop:\n{iteration_plan}"
        )

        return self.build_success_result({
            "Observation": observation_text,
            "Reasoning": reasoning_text,
            "Action": action_text,
            "is_node_completed": True,
            "current_state": updated_state,
            "node_completion_summary": node_completion_summary,
            "token_usage": {
                "total_tokens": token_usage.total_tokens if token_usage else 0,
                "input_tokens": token_usage.input_tokens if token_usage else 0,
                "output_tokens": token_usage.output_tokens if token_usage else 0,
                "model": self.planner.model
            },
        })

    def _collect_loop_milestone_descriptions(self, loop_id: Optional[str]) -> List[str]:
        """
        Collect descriptions from all computer-use nodes within the specified loop,
        ordered by their execution sequence following the edges.
        
        Args:
            loop_id: The ID of the loop to search within
            
        Returns:
            List of description strings from computer-use nodes in execution order
        """
        if not loop_id:
            return []
            
        descriptions = []
        
        # Find the loop-start node for this loop
        loop_start_id = f"{loop_id}start"
        
        # Traverse the edges from loop-start to collect nodes in order
        visited = set()
        current_node_id = loop_start_id
        
        self._log_info(f"Starting edge traversal from loop-start: {loop_start_id}")
        
        while current_node_id and current_node_id not in visited:
            visited.add(current_node_id)
            
            # Get current node data
            current_node_data = self.graph_manager.nodes.get(current_node_id)
            if not current_node_data:
                self._log_info(f"Node {current_node_id} not found in graph")
                break
                
            node_type = current_node_data.get('data', {}).get('type')
            
            # Check if this is a computer-use node in our loop
            is_in_loop = (
                current_node_data.get('parentId') == loop_id or
                current_node_data.get('data', {}).get('loop_id') == loop_id
            )
            
            if is_in_loop and node_type == 'computer-use':
                self._log_info(f"Processing computer-use {current_node_id} in execution order")
                
                # Extract description from computer-use node
                description = current_node_data.get('data', {}).get('description', '').strip()
                
                if description:
                    descriptions.append(description)
                    self._log_info(f"Added description: '{description}'")
                else:
                    # Try to build description from steps if no description field
                    steps = current_node_data.get('data', {}).get('steps', [])
                    if steps:
                        step_descriptions = []
                        for step in steps:
                            if isinstance(step, dict):
                                step_content = step.get('content', '').strip()
                            else:
                                step_content = str(step).strip()
                            
                            if step_content:
                                step_descriptions.append(step_content)
                        
                        if step_descriptions:
                            # Use first few steps as summary description
                            if len(step_descriptions) > 3:
                                combined_desc = "; ".join(step_descriptions[:3]) + f" (and {len(step_descriptions)-3} more steps)"
                            else:
                                combined_desc = "; ".join(step_descriptions)
                            descriptions.append(combined_desc)
                            self._log_info(f"Added step-based description: '{combined_desc}'")
                    
                    # Fallback to title if no description or steps
                    if not description and not steps:
                        title = current_node_data.get('data', {}).get('title', '').strip()
                        if title:
                            fallback_desc = f"Milestone: {title}"
                            descriptions.append(fallback_desc)
                            self._log_info(f"Added title-based description: '{fallback_desc}'")
            
            # Stop if we reach loop-end
            if node_type == 'loop-end':
                self._log_info(f"Reached loop-end node: {current_node_id}")
                break
            
            # Find the next node by following edges
            next_node_id = None
            for edge in self.graph_manager.edges:
                if edge.get('source') == current_node_id:
                    target_id = edge.get('target')
                    # Check if target is in the same loop
                    target_node = self.graph_manager.nodes.get(target_id)
                    if target_node:
                        target_in_loop = (
                            target_node.get('parentId') == loop_id or
                            target_node.get('data', {}).get('loop_id') == loop_id
                        )
                        if target_in_loop:
                            next_node_id = target_id
                            break
            
            current_node_id = next_node_id
            
            # Safety check to prevent infinite loops
            if len(visited) > 20:
                self._log_warning(f"Breaking edge traversal after visiting {len(visited)} nodes to prevent infinite loop")
                break
        
        self._log_info(f"Found {len(descriptions)} computer-use descriptions in execution order for loop {loop_id}")
        return descriptions
