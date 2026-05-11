import json
from typing import Dict, Optional

from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.tool_planner import FunctionalToolPlanner
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.prompt_templates.renderer import render_template


class LLMNodeHandler(BaseNodeHandler):
    """Handler for simple LLM text-generation functional node.

    Reads the node-specific query from the graph node JSON (data.llm_task_query),
    calls the LLM via the functional tool planner, and returns the generated text
    in the standard handler result schema.
    """

    def handle(
        self,
        planner: FunctionalToolPlanner,
        current_node: Dict,
        current_state: Dict,
        screenshot_path: Optional[str] = None,
        query: Optional[str] = None,
        **kwargs,
    ) -> Dict:
        node_id = self._get_node_id(current_node)
        node_title = self._get_node_title(current_node)

        self._log_info(
            f"Executing LLM Functional Node: {node_id} - {node_title} (Overall Query: {query})"
        )

        node_data = current_node.get("data", {})
        llm_task_query = node_data.get("llm_task_query") or node_data.get("task_description") or query

        if not llm_task_query:
            error_message = "No LLM task query provided in node data or request."
            self._log_error(f"{error_message} Node: {node_id}")
            return self.build_error_result(
                current_state=current_state,
                error_message=error_message,
                observation="Missing node query",
            )

        # Build prompts from templates
        system_prompt = render_template("node_llm/system_prompt.txt")
        user_prompt = render_template(
            "node_llm/user_prompt.txt",
            llm_task_query=llm_task_query,
        )

        user_messages = [
            {
                "role": "user",
                "content": [
                    user_prompt,
                    f"{screenshot_path}" if screenshot_path else "",
                ],
            }
        ]

        try:
            # Optional OpenAI Responses API tools support
            # - If node provides an explicit tools array, pass it through.
            # - Else if a convenience flag is set, enable the built-in web_search tool.
            tools = None
            if isinstance(node_data.get("tools"), list):
                tools = node_data.get("tools")
            elif node_data.get("use_web_search_tool") or node_data.get("enable_web_search"):
                tools = [{"type": "web_search"}]

            llm_response, token_usage = planner.call_llm(
                messages=user_messages,
                system_prompt=system_prompt,
                llm_model=planner.model,
                log_base_name=f"llm_node_{node_id}",
                logging_dir=self.logging_dir,
                tools=tools,
            )

            if llm_response is None:
                raise ValueError("LLM call returned None")

            # Expecting JSON with Observation/Reasoning/Instruction
            response_data = json.loads(llm_response.strip())
            self.logger.log_json(
                response_data, f"llm_node_{node_id}_response.json", self.logging_dir
            )

            observation_text = response_data.get("Observation", "No observation provided.")
            reasoning_text = response_data.get("Reasoning", "No reasoning provided.")
            generated_text = response_data.get("Instruction", response_data.get("Text", ""))

            llm_instruction = f"Generated LLM contents with query: {llm_task_query}"

            self._log_info(
                f"Generated LLM text (truncated): {generated_text[:120]}..."
            )

            updated_state = current_state.copy()
            updated_state[f"{node_id}_llm_text"] = generated_text

            return self.build_success_result({
                "Observation": observation_text,
                "Reasoning": reasoning_text,
                # For consistency with functional_node_inference expectations
                "Instruction": llm_instruction,
                "is_node_completed": True,
                "current_state": updated_state,
                "node_completion_summary": generated_text,
                "token_usage": token_usage or {},
            })

        except Exception as e:
            error_msg = f"Error processing LLM node {node_id}: {e}"
            self._log_warning(error_msg)
            return self.build_error_result(
                current_state=current_state,
                error_message=error_msg,
                observation="Error during LLM node processing",
            )
