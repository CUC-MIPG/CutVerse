"""
CUA Step Logger - 用于记录每一步的执行信息，供未来 RAG 使用

使用 ProjectManager 来管理文件，确保所有文件都写入正确的 task 目录。
"""

import base64
from datetime import datetime
from typing import Optional, Dict, Any
import uuid

from app.services.project import ProjectManager


class CUAStepLogger:
    """
    记录 CUA 每一步的执行信息
    
    目录结构（通过 ProjectManager 管理）:
    .projects/{task_id}/
        .cua/                           # CUA 操作记录（隐藏目录）
            step01/
                image_xxx.png
                metadata.json
                runtime_memory.json
            step02/
                ...
        .logs/api_logs/                 # API 日志
            cua_xxx.json
    """
    
    def __init__(self, project_manager: Optional[ProjectManager] = None):
        """
        初始化 StepLogger
        
        Args:
            project_manager: ProjectManager 实例，如果不提供则在 start_task 时创建
        """
        self._project: Optional[ProjectManager] = project_manager
        self.current_step: int = 0
        
        if project_manager:
            print(f"[CUAStepLogger] Using existing ProjectManager for task: {project_manager.task_id}")
    
    @property
    def task_id(self) -> Optional[str]:
        """获取任务 ID"""
        return self._project.task_id if self._project else None
    
    @property
    def workflow_id(self) -> Optional[str]:
        """获取工作流 ID"""
        return self._project.workflow_id if self._project else None
    
    @property
    def task_dir(self) -> Optional[str]:
        """获取任务目录（兼容旧接口）"""
        return self._project.root_dir if self._project else None
    
    def start_task(
        self,
        task_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
    ) -> str:
        """
        开始一个新任务
        
        Args:
            task_id: 任务 ID，如果不提供则自动生成
            workflow_id: 工作流 ID
            
        Returns:
            task_id
        """
        # 如果已有 ProjectManager，直接使用
        if self._project:
            self.current_step = 0
            return self._project.task_id
        
        # 创建新的 ProjectManager
        task_id = task_id or str(uuid.uuid4())
        self._project = ProjectManager(
            task_id=task_id,
            workflow_id=workflow_id,
        )
        self.current_step = 0
        
        print(f"[CUAStepLogger] Started task: {self._project.task_id}")
        print(f"[CUAStepLogger] Task directory: {self._project.root_dir}")
        
        return self._project.task_id
    
    def log_step(
        self,
        screenshot_base64: Optional[str],
        observation: str = "",
        reasoning: str = "",
        action: str = "",
        is_completed: bool = False,
        current_state: Optional[Dict[str, Any]] = None,
        node_completion_summary: str = "",
        status: str = "success",
        error_message: Optional[str] = None,
        node_id: str = "",
        node_type: str = "action",
    ) -> str:
        """
        记录一步的执行信息
        
        Args:
            screenshot_base64: 截图的 base64 编码
            observation: 观察到的内容
            reasoning: AI 的推理过程
            action: 执行的动作描述
            is_completed: 该节点是否完成
            current_state: 当前状态
            node_completion_summary: 节点完成摘要
            status: 状态 (success/error/warning)
            error_message: 错误信息
            node_id: 节点 ID
            node_type: 节点类型
            
        Returns:
            step 目录路径
        """
        if not self._project:
            raise ValueError("Task not started. Call start_task() first.")
        
        self.current_step += 1
        step_dir = self._project.get_cua_step_dir(self.current_step)
        
        # 1. 保存截图
        if screenshot_base64:
            try:
                # 移除可能的 data:image/png;base64, 前缀
                if screenshot_base64.startswith("data:"):
                    screenshot_base64 = screenshot_base64.split(",", 1)[1]
                
                image_bytes = base64.b64decode(screenshot_base64)
                self._project.write_cua_screenshot(self.current_step, image_bytes)
            except Exception as e:
                print(f"[CUAStepLogger] Failed to save screenshot: {e}")
        
        # 2. 保存 metadata.json
        metadata = {
            "workflow_id": self._project.workflow_id or "",
            "task_id": self._project.task_id or "",
            "node_id": node_id,
            "step": self.current_step,
            "ask_step": 0,
            "data_source": "",
            "time": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self._project.write_cua_metadata(self.current_step, metadata)
        
        # 3. 保存 runtime_memory.json
        runtime_memory = {
            "Observation": observation,
            "Reasoning": reasoning,
            "Action": action,
            "is_node_completed": is_completed,
            "current_state": current_state or {},
            "node_completion_summary": node_completion_summary,
            "status": status,
            "error_message": error_message,
            "processed_node_id": node_id,
            "processed_node_type": node_type,
        }
        self._project.write_cua_runtime_memory(self.current_step, runtime_memory)
        
        return step_dir
    
    def get_task_dir(self) -> Optional[str]:
        """获取当前任务目录（兼容旧接口）"""
        return self._project.root_dir if self._project else None
    
    def get_current_step(self) -> int:
        """获取当前步骤号"""
        return self.current_step
    
    def get_project_manager(self) -> Optional[ProjectManager]:
        """获取 ProjectManager 实例"""
        return self._project
