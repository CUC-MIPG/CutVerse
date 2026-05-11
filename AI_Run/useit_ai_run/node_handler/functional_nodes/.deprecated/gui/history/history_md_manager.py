import os
import shutil
from typing import Dict, Any, Optional

from useit_ai_run.utils.logger_utils import LoggerUtils
from useit_ai_run.workflow_management.flow_processor import FlowProcessor
from .markdown_line_builder import MarkdownLineBuilder

logger = LoggerUtils(component_name="history_md_manager")

class HistoryMdManager:
    """
    A class dedicated to generating and managing task history Markdown files.
    """
    def __init__(self):  
        self.logger = logger
        self.line_builder = MarkdownLineBuilder(logger)

    def _read_milestone_history(self, task_id: str, log_folder: str) -> Optional[str]:
        """Reads existing milestone history markdown content from a log file."""
        markdown_file_path = os.path.join(log_folder, "app_milestone_history.md")
        if os.path.exists(markdown_file_path):
            try:
                with open(markdown_file_path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                self.logger.logger.warning(f"Failed to read milestone history file for task {task_id}: {e}")
        return None

    def _write_milestone_history(self, task_id: str, log_folder: str, content: str, debug_log_steps = True) -> bool:
        """Writes milestone history markdown content to a log file."""
        try:
            os.makedirs(log_folder, exist_ok=True)
            markdown_file_path = os.path.join(log_folder, "app_milestone_history.md")

            # For debugging: if the original markdown file exists, copy it to a new file with a _step{n} suffix.
            if debug_log_steps:
                if os.path.exists(markdown_file_path):
                    step = 1
                    while True:
                        backup_path = os.path.join(log_folder, f"app_milestone_history_step{step}.md")
                        if not os.path.exists(backup_path):
                            break
                        step += 1
                    try:
                        shutil.copy(markdown_file_path, backup_path)
                        # self.logger.logger.info(f"Backed up existing milestone history to {backup_path}")
                    except Exception as e:
                        self.logger.logger.error(f"Failed to create backup of milestone history for task {task_id}: {e}")

            with open(markdown_file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return True
        
        except Exception as e:
            self.logger.logger.error(f"Failed to write milestone history file for task {task_id}: {e}")
            return False

    def get_milestone_history_file_info(self, task_id: str, log_folder: str) -> Dict[str, Any]:
        """Gets detailed information about the milestone history file."""
        markdown_file_path = os.path.join(log_folder, "app_milestone_history.md")
        info = { "exists": False, "path": markdown_file_path, "size": 0, "last_modified": None, "content_preview": "" }
        if os.path.exists(markdown_file_path):
            try:
                stat_info = os.stat(markdown_file_path)
                info.update({"exists": True, "size": stat_info.st_size, "last_modified": stat_info.st_mtime})
                with open(markdown_file_path, 'r', encoding='utf-8') as f:
                    content = f.read(200)
                    info["content_preview"] = content + "..." if len(content) == 200 else content
            except Exception as e:
                self.logger.logger.warning(f"Failed to get file info for milestone history {task_id}: {e}")
        return info

    def _is_node_completed(self, node_id: str, completed_nodes_data: Dict) -> bool:
        """Check if a node is completed, handling both old and new formats."""
        return node_id in completed_nodes_data


    def _generate_completed_nodes_markdown(
        self,
        task_id: str,
        flow_processor: FlowProcessor,
        completed_nodes_data: Dict[str, Any],
        nodes_dict: Dict[str, Dict[str, Any]],
        current_processing_node_id: str = None
    ) -> list:
        """Generate markdown lines for completed nodes."""
        markdown_parts = []
        
        # Process completed nodes in their execution order (order they appear in completed_nodes_data)
        for node_id in completed_nodes_data.keys():
            # Skip current processing node (it goes in "In Progress" section)
            if node_id == current_processing_node_id:
                continue
            
            # Get node info from nodes_dict
            node_info = nodes_dict.get(node_id)
            if not node_info:
                self.logger.logger.warning(f"Completed node {node_id} not found in nodes_dict")
                continue
                
            actual_type = self.line_builder._get_actual_node_type(node_info)
            self.logger.logger.debug(f"Processing completed node {node_id} ({actual_type})")
            
            # Handle specific node types for completed nodes (summary-only)
            if actual_type == "loop":
                self.line_builder.add_completed_loop_lines(markdown_parts, node_info, completed_nodes_data, flow_processor)
            elif actual_type in ["loop-start", "loop-end"]:
                # Skip loop-start and loop-end nodes as they don't provide useful information
                continue
            elif actual_type == "if-else":
                self.line_builder.add_completed_if_else_lines(markdown_parts, node_info, completed_nodes_data, flow_processor)
            elif actual_type == "computer-use":
                self.line_builder.add_completed_computer_uses_lines(markdown_parts, node_info, completed_nodes_data, flow_processor)
            elif actual_type == "web-search":
                self.line_builder.add_completed_web_search_lines(markdown_parts, node_info, completed_nodes_data, flow_processor)
            elif actual_type == "llm":
                self.line_builder.add_completed_llm_lines(markdown_parts, node_info, completed_nodes_data)
            elif actual_type == "mcp":
                self.line_builder.add_completed_mcp_lines(markdown_parts, node_info, completed_nodes_data)
            elif actual_type == "human-in-the-loop":
                self.line_builder.add_completed_hitl_lines(markdown_parts, node_info, completed_nodes_data)
            elif actual_type == "tools":
                self.line_builder.add_completed_tools_lines(markdown_parts, node_info, completed_nodes_data)
            elif actual_type in ["start", "end"]:
                self.line_builder.add_completed_generic_lines(markdown_parts, node_info, completed_nodes_data, False)
            else:
                # For start, end, tools, etc.
                self.line_builder.add_completed_generic_lines(markdown_parts, node_info, completed_nodes_data)
        
        return markdown_parts

    def _generate_current_node_markdown(
        self,
        task_id: str,
        flow_processor: FlowProcessor,
        current_processing_node_id: str,
        nodes_dict: Dict[str, Dict[str, Any]],
        session_progress: Dict[str, Any] = None
    ) -> list:
        """Generate markdown lines for the current processing node."""
        markdown_parts = []
        
        if not current_processing_node_id:
            return markdown_parts
        
        # Get current node info efficiently from the nodes dictionary
        current_node_info = nodes_dict.get(current_processing_node_id)
        
        if current_node_info:
            actual_type = self.line_builder._get_actual_node_type(current_node_info)
            
            # Debug: Log current node processing
            self.logger.logger.debug(f"Processing current node {current_processing_node_id} ({actual_type})")
            
            if actual_type == "computer-use":
                # Use comprehensive history display for computer-uses to handle loop iterations properly
                self.line_builder.add_loop_computer_use_comprehensive_history(markdown_parts, current_node_info, session_progress, task_id, flow_processor)
            elif actual_type == "if-else":
                self.line_builder.add_current_if_else_lines(markdown_parts, current_node_info)
            elif actual_type == "loop":
                self.line_builder.add_current_loop_lines(markdown_parts, current_node_info, flow_processor, session_progress)
            elif actual_type in ["loop-start", "loop-end"]:
                # Skip loop-start and loop-end nodes as they don't provide useful information
                pass
            elif actual_type == "web-search":
                self.line_builder.add_current_web_search_lines(markdown_parts, current_node_info)
            elif actual_type == "llm":
                self.line_builder.add_current_llm_lines(markdown_parts, current_node_info)
            elif actual_type == "mcp":
                self.line_builder.add_current_mcp_lines(markdown_parts, current_node_info)
            elif actual_type == "human-in-the-loop":
                self.line_builder.add_current_hitl_lines(markdown_parts, current_node_info)
            else:
                self.line_builder.add_current_generic_lines(markdown_parts, current_node_info)
        
        return markdown_parts
    
    def _generate_markdown_content(
        self,
        task_id: str,
        flow_processor: FlowProcessor,
        task_session_progress_global: Dict[str, Any]
    ) -> str:
        """Core logic for generating Markdown content by merging completed and current node sections."""
        session_progress = task_session_progress_global.get(task_id, {})
        completed_nodes_data = session_progress.get("completed_nodes", {})
        current_processing_node_id = session_progress.get("current_processing_node_id")
        
        # Debug: Log session progress details
        self.logger.logger.debug(f"Session progress for task {task_id}: completed_nodes={list(completed_nodes_data.keys())}, current_processing_node_id={current_processing_node_id}")
        
        # Get nodes dictionary (maintains same order as get_ordered_nodes)
        nodes_dict = flow_processor.graph_manager.get_nodes_dict()
        
        # Generate markdown for completed nodes
        completed_nodes_markdown = self._generate_completed_nodes_markdown(
            task_id, flow_processor, completed_nodes_data, nodes_dict, current_processing_node_id
        )
        
        # Generate markdown for current processing node
        current_node_markdown = self._generate_current_node_markdown(
            task_id, flow_processor, current_processing_node_id, nodes_dict, session_progress
        )
        
        # Merge both sections
        markdown_parts = ["# Task Progress"]
        markdown_parts.extend(["-------------Completed Nodes-------------"])
        markdown_parts.extend(completed_nodes_markdown)
        markdown_parts.extend(["-------------In Progress Node-------------"])
        markdown_parts.extend(current_node_markdown)
                    
        return "\n".join(markdown_parts)


    def _generate_markdown_content_for_finish(
        self,
        task_id: str,
        flow_processor: FlowProcessor,
        task_session_progress_global: Dict[str, Any]
    ) -> str:
        """Core logic for generating Markdown content by merging completed and current node sections."""
        session_progress = task_session_progress_global.get(task_id, {})
        completed_nodes_data = session_progress.get("completed_nodes", {})
        current_processing_node_id = session_progress.get("current_processing_node_id")
        
        # Debug: Log session progress details
        self.logger.logger.debug(f"Session progress for task {task_id}: completed_nodes={list(completed_nodes_data.keys())}, current_processing_node_id={current_processing_node_id}")
        
        # Get nodes dictionary (maintains same order as get_ordered_nodes)
        nodes_dict = flow_processor.graph_manager.get_nodes_dict()
        
        # Generate markdown for completed nodes
        completed_nodes_markdown = self._generate_completed_nodes_markdown(
            task_id, flow_processor, completed_nodes_data, nodes_dict, current_processing_node_id
        )
        
        # Generate markdown for current processing node
        current_node_markdown = self._generate_current_node_markdown(
            task_id, flow_processor, current_processing_node_id, nodes_dict, session_progress
        )

        for i, line in enumerate(current_node_markdown):
            if "Current Objective" in line:
                current_node_markdown[i] = line.replace("Current Objective", "Completed")
        
        # Merge both sections
        markdown_parts = ["# Task Progress"]
        markdown_parts.extend(["-------------Completed Nodes-------------"])
        markdown_parts.extend(completed_nodes_markdown)
        markdown_parts.extend(current_node_markdown)


                    
        return "\n".join(markdown_parts)

    def update_milestone_history(
        self,
        task_id: str,
        log_folder: str,
        task_parent_log_folder: str,
        flow_processor: FlowProcessor,
        task_session_progress_global: Dict[str, Any]
    ) -> str:
        """Incrementally updates the milestone history markdown when a node is completed."""
        new_content = self._generate_markdown_content(
            task_id, flow_processor, task_session_progress_global
        )
        self._write_milestone_history(task_id, log_folder, new_content, debug_log_steps=False)
        self._write_milestone_history(task_id, task_parent_log_folder, new_content, debug_log_steps=True)

        return new_content

    def finish_all_nodes_milestone_history(
        self,
        task_id: str,
        log_folder: str,
        task_parent_log_folder: str,
        flow_processor: FlowProcessor,
        task_session_progress_global: Dict[str, Any]
    ) -> str:
        """Finish the milestone history markdown when a task is completed."""
        new_content = self._generate_markdown_content_for_finish(
            task_id, flow_processor, task_session_progress_global
        )
        self._write_milestone_history(task_id, log_folder, new_content, debug_log_steps=False)
        self._write_milestone_history(task_id, task_parent_log_folder, new_content, debug_log_steps=True)

        return new_content

    def get_or_build_milestone_history(
        self,
        task_id: str,
        log_folder: str,
        task_parent_log_folder: str,
        flow_processor: FlowProcessor,
        task_session_progress_global: Dict[str, Any],
        force_rebuild: bool = False
    ) -> str:
        """Gets or builds the milestone history markdown, preferring to read from file to save resources."""

        new_content = self._generate_markdown_content(
            task_id, flow_processor, task_session_progress_global
        )
        
        return new_content
