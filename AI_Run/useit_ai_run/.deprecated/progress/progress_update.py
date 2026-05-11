from ast import Pass
import os
import json
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Any

from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.history.history_md_manager import HistoryMdManager

from useit_ai_run.utils.logger_utils import LoggerUtils

app_logger = LoggerUtils(component_name="progress_update")


def _save_node_checkpoint(session_cache_root_dir: str, workflow_id: str, task_id: str, 
                        session_progress: Dict[str, Any], node_id: str) -> bool:
    """Save a checkpoint for a specific node."""
    try:
        # Create workflow directory
        workflow_dir = os.path.join(session_cache_root_dir, workflow_id)
        os.makedirs(workflow_dir, exist_ok=True)
        
        # Save node-specific checkpoint
        file_path = os.path.join(workflow_dir, f"{node_id}.json")
        
        # Create a copy with serializable datetime objects
        serializable_progress = {}
        for key, value in session_progress.items():
            if isinstance(value, dict):
                serializable_progress[key] = {}
                for nested_key, nested_value in value.items():
                    if isinstance(nested_value, datetime):
                        serializable_progress[key][nested_key] = nested_value.isoformat()
                    else:
                        serializable_progress[key][nested_key] = nested_value
            else:
                serializable_progress[key] = value
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(serializable_progress, f, indent=2, ensure_ascii=False)
        
        return True
    except Exception as e:
        app_logger.logger.error(f"Failed to save node checkpoint: {str(e)}")
        return False


def _get_loop_context(flow_processor: FlowProcessor, current_node_id: str) -> Dict[str, Any]:
    """Helper function to get current loop context."""
    current_node = flow_processor.graph_manager.get_milestone_by_id(current_node_id)
    if not current_node:
        return {"in_loop": False}
    
    # Check if current node is in a loop (has parentId pointing to loop node)
    parent_id = current_node.get("parentId")
    if parent_id:
        parent_node = flow_processor.graph_manager.get_milestone_by_id(parent_id)
        if parent_node and parent_node.get("data", {}).get("type") == "loop":
            loop_state = flow_processor.node_states.get(parent_id, {})
            return {
                "in_loop": True,
                "loop_id": parent_id,
                "iteration": loop_state.get("iteration", 0)
            }
    
    # Check if current node itself is a loop node
    current_node_type = current_node.get("data", {}).get("type")
    if current_node_type == "loop":
        loop_state = flow_processor.node_states.get(current_node_id, {})
        return {
            "in_loop": True,
            "loop_id": current_node_id,
            "iteration": loop_state.get("iteration", 0)
        }
    
    return {"in_loop": False}

def _update_completed_node_with_iteration(completed_nodes: Dict, node_id: str, loop_context: Dict, 
                                        summary: str, node_actions: List, node_type: str, 
                                        extra_data: Dict = None) -> None:
    """Helper function to update completed nodes with iteration support."""
    if loop_context.get("in_loop"):
        # We're in a loop - use iteration-based structure
        loop_id = loop_context["loop_id"]
        iteration_num = loop_context["iteration"]
        
        if node_id not in completed_nodes:
            completed_nodes[node_id] = {
                "iterations": {},
                "latest_iteration": 0,
                "total_completions": 0,
                "node_type": node_type,
                "loop_context": {"loop_id": loop_id}
            }
        
        # Add this iteration's data
        iteration_key = str(iteration_num)
        completed_nodes[node_id]["iterations"][iteration_key] = {
            "summary": summary,
            "action_history": list(node_actions),
            "iteration_number": iteration_num,
            **(extra_data or {})
        }
        
        completed_nodes[node_id]["latest_iteration"] = iteration_num
        completed_nodes[node_id]["total_completions"] += 1
        
    else:
        # Regular node (not in loop) - use simple structure
        completed_nodes[node_id] = {
            "summary": summary,
            "action_history": list(node_actions),
            "node_type": node_type,
            **(extra_data or {})
        }

def update_progress(
    task_session_progress: Dict[str, Any],
    flow_processor: FlowProcessor,
    history_md_generator: HistoryMdManager,
    task_parent_log_folder: str,
    log_folder: str,
    task_id: str,
    loop_result: Dict[str, Any],
    workflow_id: Optional[str] = None,
    session_cache_root_dir: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """
    Updates (in order):
        1. action summaries 
        2. knowledge base
        3. overall session progress 
        4. milestone history md
        5. current_processing_node_id
    """
    
    # 0. Get loop result
    processed_node_id = loop_result.get("processed_node_id")
    processed_node_type = loop_result.get("processed_node_type")
    new_action_summary = loop_result.get("action_summary")
    node_completion_summary = loop_result.get("node_completion_summary")
    is_node_completed = loop_result.get("is_node_completed", False)
    is_workflow_overall_complete = loop_result.get("is_workflow_completed", False)
    next_node_id_to_process = loop_result.get("next_node_id_to_process")

    handler_outcome = loop_result.get("handler_outcome", {})
    knowledge_summary = handler_outcome.get("knowledge_summary", "")
    search_results = handler_outcome.get("search_results", {})
    knowledge_content = handler_outcome.get("knowledge_content", {})

    # 1. Update action summary list for the processed node in session progress
    if new_action_summary and processed_node_id:
        # Get or create session progress for this task
        session_progress = task_session_progress.setdefault(task_id, {
            "completed_nodes": {}, 
            "is_task_complete": False,
            "current_processing_node_id": None,
            "current_iteration_context": None,
            "current_action_history": {}  # Store current/ongoing actions
        })
        
        # Get loop context to handle iteration-based action summaries
        loop_context = _get_loop_context(flow_processor, processed_node_id)
        
        # Update current iteration context immediately for action tracking
        if loop_context.get("in_loop"):
            session_progress["current_iteration_context"] = {
                "loop_id": loop_context["loop_id"],
                "iteration_number": loop_context["iteration"]
            }
        else:
            # Clear iteration context when not in a loop
            session_progress["current_iteration_context"] = None
        
        current_action_history = session_progress.setdefault("current_action_history", {})
        
        if loop_context.get("in_loop"):
            # Handle iteration-based action summaries
            iteration_num = loop_context["iteration"]
            node_key = f"{processed_node_id}_iter_{iteration_num}"
            node_specific_list = current_action_history.setdefault(node_key, [])
            node_specific_list.append(new_action_summary)
            
            # Also maintain the main node list for backward compatibility
            main_node_list = current_action_history.setdefault(processed_node_id, [])
            # main_node_list.append(f"[Iter {iteration_num}] {new_action_summary}")
            main_node_list.append(new_action_summary)
            
        else:
            # Regular non-loop node
            node_specific_list = current_action_history.setdefault(processed_node_id, [])
            node_specific_list.append(new_action_summary)
            # app_logger.logger.info(f"Added action summary for task '{task_id}', node '{processed_node_id}'")
    elif not processed_node_id and new_action_summary:
        # app_logger.logger.warning(f"Action summary '{new_action_summary}' generated for task '{task_id}' but no processed_node_id was returned. Summary not stored by node.")
        pass


    # 2. Update knowledge base
    # For knowledge-retrieval and web-search nodes, also store search results in global state
    if processed_node_type in ["knowledge-retrieval", "web-search"] and (search_results or knowledge_content):
        task_knowledge_base = task_session_progress.setdefault(f"{task_id}_knowledge_base", {})
        results_data = knowledge_content or search_results
        
        task_knowledge_base[processed_node_id] = {
            "search_results": results_data,
            "summary": knowledge_summary or results_data.get("summary", ""),
            "timestamp": results_data.get("timestamp"),
            "query": results_data.get("query"),
            "sources": results_data.get("sources", [])
        }
        # app_logger.logger.info(f"Stored search results for {processed_node_type} node '{processed_node_id}' in task '{task_id}' knowledge base")


    # 3. Update overall session progress (reuse existing session_progress from step 1)
    session_progress = task_session_progress.get(task_id, {})
    if not session_progress:
        session_progress = task_session_progress.setdefault(task_id, {
            "completed_nodes": {}, 
            "is_task_complete": False,
            "current_processing_node_id": None,
            "current_iteration_context": None,  # Track current loop iteration context
            "current_action_history": {}
        })
    
    if processed_node_id and is_node_completed:
        completed_nodes = session_progress.setdefault("completed_nodes", {})
        
        # Get loop context for this node
        loop_context = _get_loop_context(flow_processor, processed_node_id)
        
        # Update current iteration context in session progress
        if loop_context.get("in_loop"):
            session_progress["current_iteration_context"] = {
                "loop_id": loop_context["loop_id"],
                "iteration_number": loop_context["iteration"]
            }
        else:
            # Clear iteration context when not in a loop
            session_progress["current_iteration_context"] = None
        
        # Get node actions from session progress - handle iteration-aware action summaries
        current_action_history = session_progress.get("current_action_history", {})
        if loop_context.get("in_loop"):
            # For loop nodes, get only current iteration actions
            iteration_num = loop_context["iteration"]
            node_key = f"{processed_node_id}_iter_{iteration_num}"
            current_iteration_actions = current_action_history.get(node_key, [])
            all_node_actions = current_action_history.get(processed_node_id, [])
        else:
            # For regular nodes, get all actions
            current_iteration_actions = current_action_history.get(processed_node_id, [])
            all_node_actions = current_iteration_actions
        
        # Determine final summary
        if node_completion_summary:
            final_node_summary = node_completion_summary
        elif processed_node_type in ["knowledge-retrieval", "web-search"] and knowledge_summary:
            final_node_summary = knowledge_summary
        else:
            final_node_summary = f""


        # Prepare extra data for knowledge/search nodes
        extra_data = {}
        if processed_node_type in ["knowledge-retrieval", "web-search"] and (knowledge_content or search_results):
            extra_data["knowledge_data"] = {
                "search_query": (knowledge_content or search_results).get("query") if (knowledge_content or search_results) else None,
                "search_summary": knowledge_summary,
                "search_sources": (knowledge_content or search_results).get("sources", []) if (knowledge_content or search_results) else []
            }
        if processed_node_type == "web-search" and knowledge_content:
            extra_data["knowledge_content"] = knowledge_content

        # Update completed nodes with iteration support
        _update_completed_node_with_iteration(
            completed_nodes=completed_nodes,
            node_id=processed_node_id,
            loop_context=loop_context,
            summary=final_node_summary,
            node_actions=current_iteration_actions,  # Use only current iteration actions
            node_type=processed_node_type,
            extra_data=extra_data
        )
        

    # 4. Update milestone history markdown
    # special case for end node
    if processed_node_type == "end":
        updated_history_md = history_md_generator.finish_all_nodes_milestone_history(
            task_id=task_id,
            log_folder=log_folder,
            task_parent_log_folder=task_parent_log_folder,
            flow_processor=flow_processor,
            task_session_progress_global=task_session_progress
        )

    else:
        updated_history_md = history_md_generator.update_milestone_history(
            task_id=task_id,
            log_folder=log_folder,
            task_parent_log_folder=task_parent_log_folder,
            flow_processor=flow_processor,
            task_session_progress_global=task_session_progress
        )
        # app_logger.logger.info(f"Updated milestone history markdown for task '{task_id}'")


    # 5. Update current_processing_node_id and save flow processor state
    session_progress["current_processing_node_id"] = next_node_id_to_process
    
    # Save flow processor node states for checkpoint restoration
    session_progress["node_states"] = flow_processor.node_states.copy()
    # app_logger.logger.info(f"Updated current_processing_node_id for task '{task_id}' to {next_node_id_to_process}")

    if is_workflow_overall_complete:
        session_progress["is_task_complete"] = True

    # 6. Save node-specific checkpoint if a node was just completed and workflow_id is provided
    if is_node_completed and processed_node_id and workflow_id and session_cache_root_dir:
        # Save checkpoint for the completed node
        if _save_node_checkpoint(session_cache_root_dir, workflow_id, task_id, session_progress, processed_node_id):
            # app_logger.logger.info(f"Saved checkpoint for completed node '{processed_node_id}' in workflow '{workflow_id}'")
            pass

    return updated_history_md, session_progress