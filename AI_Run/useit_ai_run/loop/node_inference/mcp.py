from typing import Dict, Optional
import time
import os

from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.tool_planner import FunctionalToolPlanner
from useit_ai_run.node_handler.node_handler_factory import handle_node_with_factory

# DEPRECATED: external_service module removed
# from useit_ai_run.external_service.file_system_apis import call_file_list_tool, call_file_sync_tool

# 使用环境变量配置
MCP_SERVER_URL = os.getenv('MCP_SERVER_URL', 'http://localhost:8080')


# Placeholder functions for deprecated file system APIs
def call_file_list_tool(vm_id: str, session_id: str, mcp_server_url: str):
    """DEPRECATED: File list tool is no longer available"""
    return False, []

def call_file_sync_tool(mcp_server_url: str, vm_id: str, session_id: str):
    """DEPRECATED: File sync tool is no longer available"""
    return False


def mcp_node_inference(
    # agent components
    flow_processor: FlowProcessor,
    planner: FunctionalToolPlanner,
    # general
    query: str,
    screenshot_path: str,
    log_folder: str,
    history_md: Optional[str],
    # active node info
    active_node_id: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    current_node_type: str,
    # node specific
    vm_id: str = "UseIt-Dev-VM",
    session_id: str = "session_id_not_found",
    mcp_server_name: str = "filesystem",
) -> Dict:
    """
    Process a functional node (including MCP nodes).
    This uses the flow_processor to handle the node and generate MCP instructions.
    """
    print(f"[useit_loop] Processing functional node {active_node_id} with functional planner")
    time_start = time.time()
    
    # Handle node using the centralized handler logic
    try:
        handler_result = handle_node_with_factory(
            flow_processor=flow_processor,
            vlm_flowlogic_planner=planner,  # Use MCP planner for functional nodes
            current_node_type=current_node_type,
            current_node_dict=current_node_dict,
            current_node_state=current_node_state,
            screenshot_path=screenshot_path,
            query=query,
            history_md=history_md,
            log_folder=log_folder,
            # mcp
            vm_id=vm_id,
            session_id=session_id,
            mcp_server_name=mcp_server_name,
        )
        error_message = handler_result.get('error')
        status = 'error' if error_message else 'success'
    except Exception as e:
        handler_result = {
            'Observation': 'Exception during MCP node handling',
            'Reasoning': 'An unexpected error occurred while handling the MCP node',
        }
        error_message = str(e)
        status = 'error'
    time_after_handler = time.time()
    
    # Token usage is now included in handler_result if any LLM calls were made
    token_usage = handler_result.get('token_usage', {})
    
    plan_details_for_response = {
        "observation": handler_result.get('Observation', "No observation."),
        "reasoning": handler_result.get('Reasoning', "No reasoning provided."),
        "action_from_planner": handler_result.get('Instruction', "Functional action")  # Use Instruction for MCP nodes
    }
        
    handler_result["processed_node_id"] = active_node_id
    handler_result["processed_node_type"] = current_node_type

    summary = handler_result.get('node_completion_summary', "No summary provided.")

    # Create action based on the functional node processing result
    if status == 'error':
        action = {"type": "error", "message": f"Error in {current_node_type} node: {error_message}"}
    else:
        action = {"type": "instruction", "message": handler_result.get('Instruction', f"Completed {current_node_type} node")}
        
    result = {
        "vlm_plan": handler_result,
        "plan_details_for_response": plan_details_for_response,
        "action": action,
        "result_node_type": "functional-node",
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
    
    return result



def mcp_node_inference_with_file_sync(
    # agent components
    flow_processor: FlowProcessor,
    planner: FunctionalToolPlanner,
    # general
    query: str,
    screenshot_path: str,
    log_folder: str,
    history_md: Optional[str],
    # active node info
    active_node_id: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    current_node_type: str,
    # node specific
    vm_id: str = "UseIt-Dev-VM",
    session_id: str = "session_id_not_found",
    mcp_server_name: str = "filesystem",
) -> Dict:

    node_result = mcp_node_inference(
        flow_processor=flow_processor,
        planner=planner,
        query=query,
        screenshot_path=screenshot_path,
        log_folder=log_folder,
        history_md=history_md,
        active_node_id=active_node_id,
        current_node_dict=current_node_dict,
        current_node_state=current_node_state,
        current_node_type=current_node_type,
        vm_id=vm_id,
        session_id=session_id,
        mcp_server_name=mcp_server_name,
    )

    # Mannually file sync
    # sync_success = call_file_sync_tool(MCP_SERVER_URL, vm_id, session_id)
    
    
    list_success, file_infos = call_file_list_tool(vm_id, session_id, MCP_SERVER_URL)
    # TODO: how to add file infos to context?
    
    
    return node_result