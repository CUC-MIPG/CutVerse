from typing import Dict, Optional
from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler


class LoopNodeHandler(BaseNodeHandler):
    """Handler for the main loop container node."""
    def handle(self, current_node: Dict, current_state: Dict, **kwargs) -> Dict:
        node_id = self._get_node_id(current_node)
        self._log_info(f"Initializing Loop Node: {node_id}")

        start_node_id = current_node.get('data', {}).get('start_node_id')

        return self.build_success_result({
            "Observation": f"",
            "Reasoning": f"",
            "Action": "Transitioning to the start node of the loop.",
            "is_node_completed": False,  # here set true to jump to the start node
            "current_state": current_state,
            "break_loop": False, # Signal to flow processor
            "next_node_id": start_node_id,
            "node_completion_summary": "Entered the loop."
        })
