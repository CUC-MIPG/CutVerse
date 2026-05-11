import json
from typing import Dict, Optional

from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.tool_planner import FunctionalToolPlanner
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.prompt_templates.renderer import render_template


class WebSearchNodeHandler(BaseNodeHandler):
    """Handler for a simple web-search planning node.

    Reads the search intent from `data.web_search_query` (or `data.query`/request `query`).
    Calls the LLM to produce a concise JSON with suggested search queries and selects a
    single `FinalQuery`. Returns it in `Instruction` for downstream tooling.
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
            f"Executing Web Search Node: {node_id} - {node_title} (Overall Query: {query})"
        )

        node_data = current_node.get("data", {})
        web_search_query = (
            node_data.get("web_search_query") or node_data.get("query") or query
        )

        if not web_search_query:
            error_message = "No web_search_query provided in node data or request."
            self._log_error(f"{error_message} Node: {node_id}")
            return self.build_error_result(
                current_state=current_state,
                error_message=error_message,
                observation="Missing web-search query",
            )

        system_prompt = render_template("node_web_search/system_prompt.txt")
        user_prompt = render_template(
            "node_web_search/user_prompt.txt",
            web_search_query=web_search_query,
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
            tools = [{"type": "web_search"}]

            llm_response, token_usage = planner.call_llm(
                messages=user_messages,
                system_prompt=system_prompt,
                llm_model=planner.model,
                log_base_name=f"web_search_node_{node_id}",
                logging_dir=self.logging_dir,
                tools=tools,
            )

            if llm_response is None:
                raise ValueError("LLM call returned None")

            response_data = json.loads(llm_response.strip())
            self.logger.log_json(
                response_data, f"web_search_node_{node_id}_response.json", self.logging_dir
            )

            observation = response_data.get("Observation", "")
            reasoning = response_data.get("Reasoning", "")
            final_query = response_data.get("FinalQuery") or web_search_query
            suggestions = response_data.get("SearchQueries", [])

            instruction = final_query
            summary = (
                f"Search for: '{final_query}'. Suggestions: {suggestions[:3]}"
                if suggestions
                else f"Search for: '{final_query}'."
            )

            updated_state = current_state.copy()
            updated_state[f"{node_id}_final_query"] = final_query
            if suggestions:
                updated_state[f"{node_id}_suggestions"] = suggestions

            return self.build_success_result({
                "Observation": observation,
                "Reasoning": reasoning,
                "Instruction": instruction,
                "is_node_completed": True,
                "current_state": updated_state,
                "node_completion_summary": summary,
                "token_usage": token_usage or {},
            })

        except Exception as e:
            error_msg = f"Error processing Web Search node {node_id}: {e}"
            self._log_warning(error_msg)
            return self.build_error_result(
                current_state=current_state,
                error_message=error_msg,
                observation="Error during Web Search node",
            )
