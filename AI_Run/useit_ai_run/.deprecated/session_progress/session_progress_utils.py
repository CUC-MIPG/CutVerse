"""
Session Progress Utilities

This module contains utility functions for saving, loading, and managing
task session progress with support for node-based checkpoints.

File Structure:
{SESSION_CACHE_ROOT_DIR}/
└── {workflow_id}/
    ├── full_progress.json          # Complete session progress
    ├── {node_id_1}.json           # Checkpoint after completing node_1
    ├── {node_id_2}.json           # Checkpoint after completing node_2
    └── {node_id_n}.json           # Checkpoint after completing node_n
"""

import os
import json
from datetime import datetime
from typing import Dict, List, Optional, Any

from useit_ai_run.utils.logger_utils import LoggerUtils


def get_task_session_progress_file_path(session_cache_root_dir: str, workflow_id: str, node_id: Optional[str] = None) -> str:
    """Get the file path for storing task session progress.
    
    Args:
        session_cache_root_dir: Root directory for session cache
        workflow_id: The workflow identifier
        node_id: Optional node ID for node-specific checkpoint. If None, returns full progress path.
    
    Returns:
        Path to the progress file
    """
    if node_id:
        return os.path.join(session_cache_root_dir, workflow_id, f"{node_id}.json")
    else:
        return os.path.join(session_cache_root_dir, workflow_id, "full_progress.json")


def save_task_session_progress(session_cache_root_dir: str, workflow_id: str, task_id: str, 
                              session_progress: Dict[str, Any], node_id: Optional[str] = None,
                              logger: Optional[LoggerUtils] = None) -> bool:
    """Save task session progress to a persistent file.
    
    Args:
        session_cache_root_dir: Root directory for session cache
        workflow_id: The workflow identifier
        task_id: The task identifier
        session_progress: The session progress data to save
        node_id: Optional node ID for saving node-specific checkpoint
        logger: Optional logger instance
    """
    try:
        # Create workflow directory
        workflow_dir = os.path.join(session_cache_root_dir, workflow_id)
        os.makedirs(workflow_dir, exist_ok=True)
        
        file_path = get_task_session_progress_file_path(session_cache_root_dir, workflow_id, node_id)
        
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
        return False


def load_task_session_progress(session_cache_root_dir: str, workflow_id: str, task_id: str, 
                              node_id: Optional[str] = None, logger: Optional[LoggerUtils] = None) -> Optional[Dict[str, Any]]:
    """Load task session progress from a persistent file.
    
    Args:
        session_cache_root_dir: Root directory for session cache
        workflow_id: The workflow identifier
        task_id: The task identifier
        node_id: Optional node ID to load checkpoint from that specific node
        logger: Optional logger instance
    """
    try:
        file_path = get_task_session_progress_file_path(session_cache_root_dir, workflow_id, node_id)
        
        if not os.path.exists(file_path):
            if logger:
                if node_id:
                    logger.logger.info(f"No checkpoint found for workflow_id: {workflow_id}, node_id: {node_id}")
                else:
                    logger.logger.info(f"No full progress file found for workflow_id: {workflow_id}, task_id: {task_id}")
            return None
            
        with open(file_path, 'r', encoding='utf-8') as f:
            progress = json.load(f)
            
        if logger:
            if node_id:
                logger.logger.info(f"Loaded checkpoint for workflow_id: {workflow_id}, node_id: {node_id}")
            else:
                logger.logger.info(f"Loaded full progress for workflow_id: {workflow_id}, task_id: {task_id}")
        return progress
        
    except Exception as e:
        if logger:
            logger.logger.error(f"Failed to load task session progress for workflow_id {workflow_id}, task_id {task_id}, node_id {node_id}: {str(e)}")
        return None


def save_all_task_session_progress(session_cache_root_dir: str, task_session_progress: Dict[str, Dict[str, Any]], 
                                  logger: Optional[LoggerUtils] = None) -> bool:
    """Save all current task session progress to persistent storage."""
    try:
        success_count = 0
        for task_id, session_progress in task_session_progress.items():
            # Extract workflow_id from session_progress if available
            workflow_id = session_progress.get("workflow_id")
            if workflow_id and save_task_session_progress(session_cache_root_dir, workflow_id, task_id, session_progress, None, logger):
                success_count += 1
            elif not workflow_id:
                if logger:
                    logger.logger.warning(f"No workflow_id found in session progress for task_id: {task_id}, skipping save")
        
        return success_count == len(task_session_progress)
        
    except Exception as e:
        if logger:
            logger.logger.error(f"Failed to save all task session progress: {str(e)}")
        return False


def load_all_existing_task_session_progress(session_cache_root_dir: str, logger: Optional[LoggerUtils] = None) -> Dict[str, Dict[str, Any]]:
    """Load all existing task session progress files into memory.
    
    Returns:
        Dictionary mapping task_id to session progress data
    """
    task_session_progress = {}
    
    try:
        if not os.path.exists(session_cache_root_dir):
            if logger:
                logger.logger.info("Session cache directory does not exist")
            return task_session_progress
            
        loaded_count = 0
        
        if logger:
            logger.logger.info(f"<=== Loading all existing task session progress files from {session_cache_root_dir} ... ===>")
        
        # Iterate through workflow directories
        for workflow_dir in os.listdir(session_cache_root_dir):
            workflow_path = os.path.join(session_cache_root_dir, workflow_dir)
            if not os.path.isdir(workflow_path):
                continue
                
            # Look for full_progress.json in each workflow directory
            full_progress_path = os.path.join(workflow_path, "full_progress.json")
            if os.path.exists(full_progress_path):
                try:
                    with open(full_progress_path, 'r', encoding='utf-8') as f:
                        progress = json.load(f)
                    
                    # Try to get task_id from the progress content
                    task_id = progress.get("task_id") or progress.get("current_task_id") or workflow_dir
                    
                    # Store workflow_id in the progress for future saves
                    progress["workflow_id"] = workflow_dir
                    
                    task_session_progress[task_id] = progress
                    loaded_count += 1
                    
                    if logger:
                        logger.logger.info(f"Loaded task session progress for workflow_id: {workflow_dir}, task_id: {task_id}")
                    
                except Exception as e:
                    if logger:
                        logger.logger.error(f"Failed to load task session progress file {full_progress_path}: {str(e)}")
        
        if logger:
            logger.logger.info(f"Loaded {loaded_count} existing task session progress files")
        
        return task_session_progress
        
    except Exception as e:
        if logger:
            logger.logger.error(f"Failed to load existing task session progress files: {str(e)}")
        return task_session_progress


def list_node_checkpoints(session_cache_root_dir: str, workflow_id: str, 
                        logger: Optional[LoggerUtils] = None) -> List[str]:
    """List all available node checkpoints for a workflow.
    
    Args:
        session_cache_root_dir: Root directory for session cache
        workflow_id: The workflow identifier
        logger: Optional logger instance
    
    Returns:
        List of node IDs that have checkpoints saved
    """
    try:
        workflow_dir = os.path.join(session_cache_root_dir, workflow_id)
        if not os.path.exists(workflow_dir):
            return []
            
        checkpoints = []
        for filename in os.listdir(workflow_dir):
            if filename.endswith(".json") and filename != "full_progress.json":
                node_id = filename[:-len(".json")]
                checkpoints.append(node_id)
                
        return checkpoints
        
    except Exception as e:
        if logger:
            logger.logger.error(f"Failed to list node checkpoints for workflow {workflow_id}: {str(e)}")
        return []


def get_session_progress_info(session_cache_root_dir: str, workflow_id: str, 
                             logger: Optional[LoggerUtils] = None) -> Dict[str, Any]:
    """Get information about session progress and checkpoints for a workflow.
    
    Args:
        session_cache_root_dir: Root directory for session cache
        workflow_id: The workflow identifier
        logger: Optional logger instance
    
    Returns:
        Dictionary with session progress information
    """
    try:
        workflow_dir = os.path.join(session_cache_root_dir, workflow_id)
        
        if not os.path.exists(workflow_dir):
            return {
                "exists": False,
                "workflow_id": workflow_id,
                "full_progress_exists": False,
                "checkpoints": [],
                "checkpoint_count": 0
            }
        
        # Check for full progress file
        full_progress_path = os.path.join(workflow_dir, "full_progress.json")
        full_progress_exists = os.path.exists(full_progress_path)
        
        # Get checkpoint list
        checkpoints = list_node_checkpoints(session_cache_root_dir, workflow_id, logger)
        
        return {
            "exists": True,
            "workflow_id": workflow_id,
            "full_progress_exists": full_progress_exists,
            "checkpoints": checkpoints,
            "checkpoint_count": len(checkpoints)
        }
        
    except Exception as e:
        if logger:
            logger.logger.error(f"Failed to get session progress info for workflow {workflow_id}: {str(e)}")
        return {
            "exists": False,
            "workflow_id": workflow_id,
            "error": str(e)
        }
