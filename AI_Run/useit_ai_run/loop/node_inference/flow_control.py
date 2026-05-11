import time
from typing import Dict, Optional
from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.flowlogic_planner import FlowLogicPlanner

from useit_ai_run.node_handler.node_handler_factory import handle_node_with_factory


def flow_control_node_inference(
    # agent components
    flow_processor: FlowProcessor,
    vlm_flowlogic_planner: FlowLogicPlanner,
    # parameters from useit_loop
    query: str,
    screenshot_path: str,
    log_folder: str,
    history_md: Optional[str],
    # active node info
    active_node_id: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    current_node_type: str
) -> Dict:
    """
    Process a flow control node.
    This uses the flow_processor to handle the node and determine the next step.
    """
    print(f"[useit_loop] Processing flow control node {active_node_id} with flow processor")
    time_start = time.time()
    
    # Handle node using the centralized handler logic
    try:
        handler_result = handle_node_with_factory(
            flow_processor=flow_processor,
            vlm_flowlogic_planner=vlm_flowlogic_planner,
            current_node_type=current_node_type,
            current_node_dict=current_node_dict,
            current_node_state=current_node_state,
            screenshot_path=screenshot_path,
            query=query,
            history_md=history_md,
            log_folder=log_folder,
        )
        error_message = handler_result.get('error')
        status = 'error' if error_message else 'success'
    except Exception as e:
        handler_result = {
            'Observation': 'Exception during flow control handling',
            'Reasoning': 'An unexpected error occurred while handling the flow control node',
        }
        error_message = str(e)
        status = 'error'
    time_after_handler = time.time()
    
    # Token usage is now included in handler_result if any LLM calls were made
    token_usage = handler_result.get('token_usage', {})
    
    plan_details_for_response = {
        "observation": handler_result.get('Observation', "No observation."),
        "reasoning": handler_result.get('Reasoning', "No reasoning provided."),
        "action_from_planner": handler_result.get('Action', "Flow control action")
    }
        
    handler_result["processed_node_id"] = active_node_id
    handler_result["processed_node_type"] = current_node_type

    summary = handler_result.get('node_completion_summary', "No summary provided.")

    # Create a simple action based on the node type for non-actionable flow nodes
    if current_node_type == "end":
        action = {"type": "finish", "message": "Workflow completed"}
    else:
        action = {"type": "continue", "message": f"Completed {current_node_type} node"}
        
    result = {
        "vlm_plan": handler_result,
        "plan_details_for_response": plan_details_for_response,
        "action": action,
        "result_node_type": current_node_type,
        "node_summary": summary,
        "token_usage": token_usage,  # Add token usage by model
        "status": status,
        "error_message": error_message if status == 'error' else None,
    }
    time_end = time.time()
    result["timing_usage"] = {
        "handler_time_seconds": time_after_handler - time_start,
        "packaging_time_seconds": time_end - time_after_handler,
        "total_node_time_seconds": time_end - time_start,
    }
    
    # Add summary to result, which is a more informative summary for flow control node processing
    # result["node_summary"] = node_summary(result, current_node_type, current_node_dict)

    return result 