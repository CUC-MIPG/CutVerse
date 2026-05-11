from typing import Dict, Optional
from useit_ai_run.node_handler.logic_nodes.base import BaseNodeHandler

class LoopStartNodeHandler(BaseNodeHandler):
    """Handler for the loop-start node, marking the beginning of an iteration."""
    def handle(self, current_node: Dict, current_state: Dict, **kwargs) -> Dict:
        node_id = self._get_node_id(current_node)
        loop_id = current_node.get('data', {}).get('loop_id')
        self._log_info(f"Executing Loop Start Node: {node_id} for Loop: {loop_id}")

        return self.build_success_result({
            "Observation": "",
            "Reasoning": "",
            "Action": "Starting a new loop iteration.",
            "is_node_completed": True,
            "current_state": current_state,
            "node_completion_summary": "Started a new loop iteration."
        })
