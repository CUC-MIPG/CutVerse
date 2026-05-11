import os
import time
import json
from flask import Flask, request, jsonify
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple, Optional, Any
import traceback

from useit_ai_run.loop import useit_loop
from useit_ai_run.progress.progress_update import update_progress
from useit_ai_run.utils import LoggerUtils, save_base64_image, get_api_keys

from useit_ai_run.app_utils import (
    initialize_agent_components,
    setup_directories,
    setup_timezone_for_flask,
    setup_logging_directory,
    get_or_create_flow_processor,
    format_server_response,
    validate_request_generate_action,
    validate_request_generate_action_from_checkpoint
)

from useit_ai_run.session_progress.session_progress_utils import (
    get_task_session_progress_file_path,
    save_task_session_progress,
    load_task_session_progress,
    save_all_task_session_progress,
    load_all_existing_task_session_progress,
    list_node_checkpoints,
)

from useit_ai_run.user_usage import (
    UsageTracker,
)

from useit_ai_run.external_service.coin_apis.app_integration import (
    handle_app_coins_spending,
)


# --- CONSTANTS & CONFIGURATION ---
from config import app_config
UTC_PLUS_8 = timezone(timedelta(hours=8))
CACHE_FOLDER = app_config['cache_folder']
OOTB_LOG_DIR = app_config['ootb_log_dir']
APP_LOG_DIR = app_config['app_log_dir']
RUN_LOG_DIR = app_config['run_log_dir']
GRAPH_DATABASE_DIR = app_config['graph_database_dir']
SESSION_CACHE_ROOT_DIR = app_config['session_cache_root_dir']
USER_USAGE_CACHE_ROOT_DIR = app_config['user_usage_cache_root_dir']

api_keys = get_api_keys()

# --- SETUP ---
setup_timezone_for_flask()
setup_directories()
app_logger = LoggerUtils(component_name="app")

app = Flask(__name__)

# --- GLOBAL STATE ---
# In-memory cache for FlowProcessors to maintain state across requests for the same task_id
task_id_to_flow_processor: Dict = {}

# Tracks overall session progress including completed node summaries and their action histories
task_session_progress: Dict[str, Dict[str, Any]] = {}

# User usage and cost tracking for billing and monitoring
usage_tracker = UsageTracker(USER_USAGE_CACHE_ROOT_DIR, app_logger)


# --- LOAD EXISTING TASK SESSION PROGRESS ---
# Load all existing task session progress files at startup
task_session_progress.update(
    load_all_existing_task_session_progress(SESSION_CACHE_ROOT_DIR, app_logger)
)

# --- AGENT COMPONENTS INITIALIZATION ---
agent_components = initialize_agent_components(
    cache_folder=CACHE_FOLDER,
    api_keys=api_keys,
)


# --- HELPER FUNCTIONS ---
def _setup_request_processing(data: Dict, endpoint_prefix: str) -> Tuple[str, str, str, str, bool]:
    """Common setup for request processing.
    
    Returns:
        Tuple of (log_folder, task_parent_folder, screenshot_path, screenshot_base64, is_casual_run)
    """
    # Note: Graph processing is now handled by GraphManager from Supabase
    # No need to process local graph.json files

    log_folder, task_parent_folder, is_casual_run = setup_logging_directory(
        data["task_id"], 
        run_log_dir=RUN_LOG_DIR, 
        endpoint_prefix=endpoint_prefix
        )
    screenshot_base64 = data.pop("screenshot")
    app_logger.log_json(data, f"api_request_{endpoint_prefix.replace('-', '_')}.json", log_folder)
    
    screenshot_path = save_base64_image(screenshot_base64, log_folder)
    return log_folder, task_parent_folder, screenshot_path, screenshot_base64, is_casual_run


def _prepare_checkpoint_progress(data: Dict, existing_session_progress: Dict, checkpoint_node_id: str) -> Tuple[Dict, Dict]:
    """Prepare session progress and action history for checkpoint processing."""
    completed_nodes = existing_session_progress.get("completed_nodes", {})
    current_action_history = existing_session_progress.get("current_action_history", {})
    
    # Get the workflow node order to filter actions properly  
    try:
        flow_processor = task_id_to_flow_processor.get(data["task_id"])
        if flow_processor:
            ordered_nodes = flow_processor.graph_manager.get_ordered_nodes()
            node_order = {node["id"]: idx for idx, node in enumerate(ordered_nodes)}
            checkpoint_order = node_order.get(checkpoint_node_id, -1)
            app_logger.logger.info(f"Checkpoint node {checkpoint_node_id} is at order position {checkpoint_order}")
        else:
            node_order = {}
            checkpoint_order = -1
    except Exception as e:
        app_logger.logger.warning(f"Could not determine node order: {str(e)}, including all actions")
        node_order = {}
        checkpoint_order = -1
        
    consolidated_action_history = {}
    
    # Add actions from completed nodes that come up to and including the checkpoint node
    for node_id, node_data in completed_nodes.items():
        # Include nodes up to and including the checkpoint node
        if checkpoint_order >= 0 and node_order.get(node_id, 0) > checkpoint_order:
            app_logger.logger.info(f"Skipping actions from node {node_id} (comes after checkpoint)")
            continue
            
        if isinstance(node_data, dict) and "action_history" in node_data:
            consolidated_action_history[node_id] = node_data["action_history"]
        elif isinstance(node_data, dict) and "iterations" in node_data:
            # Handle iteration-based structure for loop nodes
            all_actions = []
            for iter_key, iter_data in node_data["iterations"].items():
                if "action_history" in iter_data:
                    all_actions.extend(iter_data["action_history"])
            consolidated_action_history[node_id] = all_actions
    
    # For current actions, include those up to and including the checkpoint
    for node_id, actions in current_action_history.items():
        # Include current actions up to and including checkpoint
        if checkpoint_order >= 0 and node_order.get(node_id, 0) > checkpoint_order:
            app_logger.logger.info(f"Skipping current actions from node {node_id} (comes after checkpoint)")
            continue
            
        if node_id not in consolidated_action_history:
            consolidated_action_history[node_id] = []
        consolidated_action_history[node_id].extend(actions)

    app_logger.logger.info(f"Consolidated action history for {len(consolidated_action_history)} nodes")
    
    # Filter session progress for checkpoint: include completed nodes up to and including checkpoint
    filtered_session_progress = existing_session_progress.copy()
    if checkpoint_order >= 0:
        filtered_completed_nodes = {}
        for node_id, node_data in completed_nodes.items():
            # Include nodes up to and including the checkpoint
            if node_order.get(node_id, 0) <= checkpoint_order:
                filtered_completed_nodes[node_id] = node_data
        filtered_session_progress["completed_nodes"] = filtered_completed_nodes
        app_logger.logger.info(f"Filtered completed nodes for checkpoint: {len(filtered_completed_nodes)} of {len(completed_nodes)} nodes (including checkpoint)")
    else:
        # If no order could be determined, include all completed nodes
        app_logger.logger.info(f"Using all completed nodes: {len(completed_nodes)} nodes")
    
    return filtered_session_progress, consolidated_action_history


def _process_request_gen_action(
    data: Dict,
    screenshot_path: str,
    screenshot_base64: str,
    log_folder: str,
    task_parent_folder: str,
    is_checkpoint: bool = False,
    checkpoint_node_id: Optional[str] = None
) -> Dict:
    """Common request processing logic for both normal and checkpoint requests.
    
    Args:
        data: Request data
        screenshot_path: Path to saved screenshot
        screenshot_base64: Base64 encoded screenshot data
        log_folder: Current request log folder
        task_parent_folder: Task parent log folder
        is_checkpoint: Whether this is a checkpoint request
        checkpoint_node_id: Node ID for checkpoint (if applicable)
        
    Returns:
        Response dictionary
    """
    request_time = time.time()
    
    # Get or create flow processor
    flow_processor = get_or_create_flow_processor(
        task_id_to_flow_processor=task_id_to_flow_processor,
        task_id=data["task_id"],
        workflow_id=data["workflow_id"],
    )

    # Handle session progress loading differently for checkpoints vs normal
    if is_checkpoint and checkpoint_node_id:
        # Load existing task session progress for checkpoint
        existing_session_progress = task_session_progress.get(data["task_id"])
        
        if not existing_session_progress:
            # Try to load from persistent storage - load checkpoint from the specific node
            loaded_progress = load_task_session_progress(SESSION_CACHE_ROOT_DIR, data["workflow_id"], data["task_id"], checkpoint_node_id, app_logger)
            if loaded_progress:
                task_session_progress[data["task_id"]] = loaded_progress
                existing_session_progress = loaded_progress
                app_logger.logger.info(f"Loaded checkpoint from node {checkpoint_node_id} for task_id: {data['task_id']}")
            else:
                # Fallback to loading full progress if no node checkpoint exists
                loaded_progress = load_task_session_progress(SESSION_CACHE_ROOT_DIR, data["workflow_id"], data["task_id"], None, app_logger)
                if loaded_progress:
                    task_session_progress[data["task_id"]] = loaded_progress
                    existing_session_progress = loaded_progress
                    app_logger.logger.info(f"Loaded full task session progress (no node checkpoint) for task_id: {data['task_id']}")
                else:
                    existing_session_progress = {}
                    app_logger.logger.warning(f"No checkpoint or full progress found for task_id: {data['task_id']}, node_id: {checkpoint_node_id}")
        
        # Prepare checkpoint-specific progress and action history
        filtered_session_progress, action_history = _prepare_checkpoint_progress(data, existing_session_progress, checkpoint_node_id)
        
        # Set up flow processor state for checkpoint
        next_processing_node_id = existing_session_progress.get("current_processing_node_id")
        if next_processing_node_id:
            flow_processor.active_node_id = next_processing_node_id
            app_logger.logger.info(f"Set active node to continue from checkpoint state: {next_processing_node_id}")
        else:
            flow_processor.active_node_id = checkpoint_node_id
            app_logger.logger.warning(f"No next processing node found in checkpoint, starting from checkpoint node: {checkpoint_node_id}")
        
        # Restore node states from checkpoint
        if "node_states" in existing_session_progress:
            flow_processor.node_states = existing_session_progress["node_states"].copy()
            app_logger.logger.info(f"Restored {len(flow_processor.node_states)} node states from checkpoint")
        else:
            flow_processor.node_states = {}
            app_logger.logger.info(f"Starting with fresh node states")
        
        flow_processor.node_states.setdefault(flow_processor.active_node_id, {})
        
        # Use checkpoint-specific session progress
        current_task_session_progress = {data["task_id"]: filtered_session_progress}
        
    else:
        # Normal request - use global session progress
        action_history = {}
        current_task_session_progress = task_session_progress

    # Generate milestone history
    milestone_history_md = agent_components["history_md_generator"].get_or_build_milestone_history(
        task_id=data["task_id"],
        task_parent_log_folder=task_parent_folder,
        log_folder=log_folder,
        flow_processor=flow_processor,
        task_session_progress_global=current_task_session_progress,
    )

    # Log milestone history
    app_logger.log_text(milestone_history_md, "app_milestone_history.md", log_folder)
    app_logger.logger.info(f"Running main task loop{' from checkpoint' if is_checkpoint else ''} for task_id {data['task_id']}")

    specified_actor_model = data.get("actor_model", "oai-operator")
    vm_id = data.get("vm_id", "UseIt-Dev-VM")

    # Run main loop
    loop_result = useit_loop(
        flow_processor=flow_processor,
        vlm_gui_planner=agent_components["vlm_gui_planner"],
        vlm_flowlogic_planner=agent_components["vlm_flowlogic_planner"],
        vlm_tool_planner=agent_components["vlm_tool_planner"],
        gui_parser=agent_components["gui_parser"],
        teachmode_actor=agent_components["teachmode_actor"],
        task_id=data["task_id"],
        query=data["query"],
        screenshot=screenshot_base64,
        screenshot_path=screenshot_path,
        uia_data=data["uia_data"],
        action_history=action_history,
        log_folder=log_folder,
        history_md=milestone_history_md,
        actor_model=specified_actor_model,
        vm_id=vm_id,
    )
    
    # Log loop result
    app_logger.log_json(loop_result, "useit_loop_result.json", log_folder)
    
    # Update progress
    session_cache_dir = None if is_checkpoint else SESSION_CACHE_ROOT_DIR  # Disable saving for checkpoints
    
    milestone_md, session_progress = update_progress(
        task_session_progress=current_task_session_progress,
        flow_processor=flow_processor,
        history_md_generator=agent_components["history_md_generator"],
        log_folder=log_folder,
        task_parent_log_folder=task_parent_folder,
        task_id=data["task_id"],
        loop_result=loop_result,
        workflow_id=data["workflow_id"],
        session_cache_root_dir=session_cache_dir
        )
    
    # Ensure workflow_id and task_id are stored in session_progress
    session_progress["workflow_id"] = data["workflow_id"]
    session_progress["task_id"] = data["task_id"]
    loop_result["milestone_md"] = milestone_md
        
    # Log milestone and session progress
    app_logger.log_json({"milestone_md": milestone_md}, "app_milestone_md.json", log_folder)
    app_logger.log_json({"session_progress": session_progress}, "app_session_progress.json", log_folder)
    
    # Save updated session progress to persistent storage (only for normal requests)
    if not is_checkpoint:
        save_task_session_progress(SESSION_CACHE_ROOT_DIR, data["workflow_id"], data["task_id"], session_progress, None, app_logger)

    # Format response
    response = format_server_response(
        loop_result=loop_result,
        task_id=data["task_id"],
        task_session_progress=current_task_session_progress,
        log_folder=log_folder
    )
    
    # Extract token usage and record cost
    token_usage = loop_result.get("token_usage", {})

    if token_usage and data["user_id"]:

        cost_result = usage_tracker.record_usage_with_cost(
            user_id=data["user_id"],
            task_id=data["task_id"],
            workflow_id=data["workflow_id"],
            node_id=loop_result.get("processed_node_id"),
            node_type=loop_result.get("processed_node_type", "unknown"),
            token_usage=token_usage,
            run_type="checkpoint" if is_checkpoint else "normal"
        )
        cost_info = cost_result.get("cost_breakdown", {})
        step_cost_usd = cost_result.get("step_cost_usd", 0.0)
        total_task_cost = cost_result.get("total_task_cost_usd", 0.0)

        # Add token usage and cost information to response
        response["token_usage"] = token_usage
        if cost_info:
            response["cost_breakdown"] = cost_info
            response["total_task_cost_usd"] = total_task_cost
            response["step_cost_usd"] = step_cost_usd
    
        # Log token usage
        token_usage_data = {
            "token_usage": token_usage,
            "cost_breakdown": cost_info,
            "step_cost_usd": step_cost_usd,
            "total_task_cost_usd": total_task_cost,
            "user_id": data["user_id"],
            "task_id": data["task_id"],
            "workflow_id": data["workflow_id"],
            "timestamp": datetime.now(UTC_PLUS_8).isoformat()
        }
        app_logger.log_json(token_usage_data, "app_token_usage.json", log_folder)
        
        # Handle coins system spending if there's a cost
        coins_spend_result = handle_app_coins_spending(
            user_id=data["user_id"],
            task_id=data["task_id"], 
            step_cost_usd=step_cost_usd,
            log_folder=log_folder
        )
        
        # Add coins spending information to response
        response["coins_spend"] = coins_spend_result
    

    # Log timing information
    processing_time = time.time() - request_time
    app_logger.logger.info(f"Request for task {data['task_id']} processed in {processing_time:.2f} seconds")
    app_logger.log_json({"server_total_processing_time_seconds": processing_time}, "app_timing.json", log_folder)

    # Add timing to API response
    response["timing_usage"] = loop_result.get("timing_usage", {})
    response["timing_usage"].update({"server_total_processing_time_seconds": processing_time})

    return response


# --- ENDPOINTS ---
@app.route('/')
def home():
    """Home endpoint to verify server is running."""
    app_logger.logger.info("Home endpoint accessed")
    return "Hello from Useit AI Run server"


# a standard request template
# standard_request_template = {
#     "user_id": "string",
#     "task_id": "string",
#     "workflow_id": "string",
#     "query": "string",
#     "uia_data": "dict",
#     "screenshot": "imagebase64",
# }
@app.route('/generate_action', methods=['POST'])
def generate_action():
    """Main API endpoint to generate the next action based on the current UI state."""
    data = request.json
    
    is_valid, error_message = validate_request_generate_action(data)
    if not is_valid:
        app_logger.logger.error(f"Invalid request: {error_message}")
        return jsonify({"error": error_message}), 400

    try:
        # Common setup
        log_folder, task_parent_folder, screenshot_path, screenshot_base64, is_casual_run = _setup_request_processing(data, "gen-act")
        
        app_logger.logger.info(f"Processing normal request for task_id {data['task_id']}")
        
        # Process request using common logic
        response = _process_request_gen_action(
            data=data,
            screenshot_path=screenshot_path,
            screenshot_base64=screenshot_base64,
            log_folder=log_folder,
            task_parent_folder=task_parent_folder,
            is_checkpoint=False
        )

        return jsonify(response)
        
    except Exception as e:
        error_message = f"Error processing request for task {data['task_id']}: {str(e)}, traceback: {traceback.format_exc()}"
        app_logger.logger.error(error_message)
        if 'log_folder' in locals():
            app_logger.log_text(error_message, "app_error_traceback.log", log_folder)
        return jsonify({"error": error_message}), 500
    

@app.route('/generate_action_from_checkpoint', methods=['POST'])
def generate_action_from_checkpoint():
    """API endpoint to generate the next action starting from a specific checkpoint node.
    
    NOTE: This is a debugging function that runs in isolation. It does NOT:
    - Save any changes to persistent storage (full_progress.json or node checkpoints)
    - Modify the original in-memory task_session_progress
    
    This ensures checkpoint debugging runs don't affect subsequent normal runs.
    """
    data = request.json

    # Validate basic request structure
    is_valid, error_message = validate_request_generate_action_from_checkpoint(data)
    if not is_valid:
        app_logger.logger.error(f"Invalid request: {error_message}")
        return jsonify({"error": error_message}), 400
    
    try:
        # Extract checkpoint node ID from request
        checkpoint_node_id = data.get("node_id")
        
        log_folder, task_parent_folder, screenshot_path, screenshot_base64, is_casual_run = _setup_request_processing(data, "gen-act-ckpt")
        
        app_logger.logger.info(f"Starting from checkpoint node {checkpoint_node_id} for task_id {data['task_id']}")
        
        # Process request using common logic
        response = _process_request_gen_action(
            data=data,
            screenshot_path=screenshot_path,
            screenshot_base64=screenshot_base64,
            log_folder=log_folder,
            task_parent_folder=task_parent_folder,
            is_checkpoint=True,
            checkpoint_node_id=checkpoint_node_id
        )

        return jsonify(response)
        
    except Exception as e:
        error_message = f"Error processing checkpoint request for task {data['task_id']}: {str(e)}, traceback: {traceback.format_exc()}"
        app_logger.logger.error(error_message)
        if 'log_folder' in locals():
            app_logger.log_text(error_message, "app_error_traceback_checkpoint.log", log_folder)
        return jsonify({"error": error_message}), 500


@app.route("/task_progress/get_task_session_progress", methods=["POST"])
def get_task_session_progress():
    """Get the current task session progress for a specific task.
    
    Request JSON:
        workflow_id (required): The workflow identifier
        task_id (required): The task identifier
    """
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Missing JSON request body"}), 400
            
        workflow_id = data.get("workflow_id")
        task_id = data.get("task_id")
        
        if not workflow_id or not task_id:
            return jsonify({"error": "Missing required field: workflow_id or task_id"}), 400
        
        # First check in-memory
        session_progress = task_session_progress.get(task_id)
        
        if not session_progress:
            # Try to load from persistent storage
            session_progress = load_task_session_progress(SESSION_CACHE_ROOT_DIR, workflow_id, task_id, None, app_logger)
            if session_progress:
                task_session_progress[task_id] = session_progress
        
        if session_progress:
            return jsonify({
                "workflow_id": workflow_id,
                "task_id": task_id,
                "session_progress": session_progress,
                "loaded_from": "memory" if task_id in task_session_progress else "persistent_storage"
            }), 200
        else:
            return jsonify({"error": f"No session progress found for workflow_id: {workflow_id}, task_id: {task_id}"}), 404
            
    except Exception as e:
        app_logger.logger.error(f"Error retrieving task session progress: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/task_progress/list_available_checkpoints", methods=["POST"])
def list_available_checkpoints():
    """Get a list of all available node checkpoints for a workflow.
    
    Request JSON:
        workflow_id (required): The workflow identifier
    """
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Missing JSON request body"}), 400
            
        workflow_id = data.get("workflow_id")
        if not workflow_id:
            return jsonify({"error": "Missing required field: workflow_id"}), 400
            
        checkpoints = list_node_checkpoints(SESSION_CACHE_ROOT_DIR, workflow_id, app_logger)
        
        return jsonify({
            "workflow_id": workflow_id,
            "checkpoints": checkpoints,
            "checkpoint_count": len(checkpoints)
        }), 200
        
    except Exception as e:
        app_logger.logger.error(f"Error getting checkpoints: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/task_progress/check_available_checkpoint", methods=["POST"])
def check_available_checkpoint():
    """Check if a specific checkpoint is available for a given workflow_id and node_id.
    
    This endpoint is useful before calling generate_action_from_checkpoint to verify
    that the required checkpoint data exists.
    
    Request JSON:
        workflow_id (required): The workflow identifier
        node_id (required): The node identifier to check
    """
    try:
        data = request.json
        if not data:
            return jsonify({"available": False, "error": "Missing JSON request body"}), 400
            
        workflow_id = data.get("workflow_id")
        node_id = data.get("node_id")
        
        if not workflow_id: return jsonify({"available": False, "error": "Missing required field: workflow_id"}), 400
        if not node_id: return jsonify({"available": False, "error": "Missing required field: node_id"}), 400
        
        # Check if the specific node checkpoint exists
        checkpoint_progress = load_task_session_progress(SESSION_CACHE_ROOT_DIR, workflow_id, None, node_id, app_logger)
        
        if checkpoint_progress:
            # Checkpoint exists - gather detailed information
            result = {
                "available": True,
                "workflow_id": workflow_id,
                "node_id": node_id,
                "checkpoint_info": {
                    "task_id": checkpoint_progress.get("task_id"),
                    "current_processing_node_id": checkpoint_progress.get("current_processing_node_id"),
                    "completed_nodes_count": len(checkpoint_progress.get("completed_nodes", {})),
                    "current_actions_count": len(checkpoint_progress.get("current_action_history", {})),
                    "has_node_states": "node_states" in checkpoint_progress,
                }
            }
            
            # Get file info
            checkpoint_file_path = get_task_session_progress_file_path(SESSION_CACHE_ROOT_DIR, workflow_id, node_id)
            if os.path.exists(checkpoint_file_path):
                file_stats = os.stat(checkpoint_file_path)
                result["checkpoint_info"]["file_size_bytes"] = file_stats.st_size
                result["checkpoint_info"]["file_modified_time"] = datetime.fromtimestamp(file_stats.st_mtime, UTC_PLUS_8).isoformat()
            
            app_logger.logger.info(f"Checkpoint available for workflow_id: {workflow_id}, node_id: {node_id}")
            return jsonify(result), 200
            
        else:
            # Checkpoint doesn't exist
            result = {
                "available": False,
                "workflow_id": workflow_id,
                "node_id": node_id,
            }
            
            app_logger.logger.info(f"Checkpoint NOT available for workflow_id: {workflow_id}, node_id: {node_id}")
            return jsonify(result), 404
            
    except Exception as e:
        error_message = f"Error checking checkpoint availability: {str(e)}"
        app_logger.logger.error(error_message)
        return jsonify({
            "available": False,
            "error": error_message
        }), 500


@app.route("/user_usage/get_user_total_usage", methods=["POST"])
def get_user_total_usage():
    """Get user total tokens, model breakdown, and total cost across all tasks.
    
    Request JSON:
        user_id (required): The user identifier
    """
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Missing JSON request body"}), 400
            
        user_id = data.get("user_id")
        if not user_id:
            return jsonify({"error": "Missing required field: user_id"}), 400
            
        # Get user total usage and cost summary
        user_totals = usage_tracker.get_user_total_usage(user_id)
        
        return jsonify(user_totals), 200
        
    except Exception as e:
        app_logger.logger.error(f"Error retrieving user totals: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/user_usage/get_user_task_cost", methods=["POST"])
def get_user_task_cost():
    """Get usage and cost summary for a specific user/task.
    
    Request JSON:
        user_id (required): The user identifier
        task_id (required): The task identifier
    """
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Missing JSON request body"}), 400
            
        user_id = data.get("user_id")
        task_id = data.get("task_id")
        if not user_id or not task_id:
            return jsonify({"error": "Missing required field: user_id or task_id"}), 400
        
        # Get task cost summary
        task_summary = usage_tracker.get_user_task_cost_summary(user_id, task_id)
        return jsonify(task_summary), 200
        
    except Exception as e:
        app_logger.logger.error(f"Error retrieving user task summary: {str(e)}")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # import atexit
    # # Register cleanup function to save all task session progress on exit
    # def cleanup_on_exit():
    #     app_logger.logger.info("Server shutting down, saving all task session progress...")
    #     save_all_task_session_progress(SESSION_CACHE_ROOT_DIR, task_session_progress, app_logger)
    
    # atexit.register(cleanup_on_exit)
    
    port = int(os.environ.get("PORT", 5000))
    app_logger.logger.info(f"Starting Useit AI Run server on host 0.0.0.0 port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)