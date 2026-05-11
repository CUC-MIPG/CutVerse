"""
ProjectManager - 项目文件管理器

所有 Node/Agent 通过它来读写文件，确保所有文件都写入正确的 task 目录。

目录结构:
.projects/{task_id}/
├── .meta/                          # 元数据目录
│   ├── task.json                   # 任务基本信息（创建时间、状态、用户等）
│   └── manifest.json               # 文件清单（用于前端快速列出文件）
│
├── .planning/                      # AI Planning 产物（隐藏目录）
│   ├── todo.md                     # AI 生成的任务计划
│   └── workflow.json               # 生成的工作流配置
│
├── .cua/                           # CUA 操作记录（隐藏目录）
│   ├── step01/
│   │   ├── screenshot.png
│   │   ├── metadata.json
│   │   └── runtime_memory.json
│   └── step02/
│       └── ...
│
├── downloads/                      # 从网上下载的文件
│   ├── reference_image.png
│   └── data.xlsx
│
├── outputs/                        # 生成的产物
│   ├── report.docx
│   ├── design.dwg
│   └── export/
│       └── channel_comparison.pdf
│
├── workspace/                      # 工作区（用户可编辑的文件）
│   ├── main.py
│   ├── config.json
│   └── ...
│
└── .logs/                          # 运行日志（隐藏目录）
    ├── cua_node/                   # CUA Node 日志
    │   └── cua_20251128_xxx.json
    └── rag_node/                   # RAG Node 日志
        └── rag_run_20251128_xxx.json
"""

import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, asdict
from enum import Enum
from dotenv import load_dotenv

load_dotenv()


def remove_json_comments(json_string: str) -> str:
    """
    移除 JSON 字符串中的注释（LLM 有时会错误地添加注释）
    
    支持移除:
    - 单行注释: // comment
    - 多行注释: /* comment */
    
    注意: 只移除不在字符串内的注释
    """
    # 移除单行注释 (// ...)
    # 使用负向后行断言确保不在字符串内
    result = re.sub(r'(?<!["\':])\s*//[^\n]*', '', json_string)
    
    # 移除多行注释 (/* ... */)
    result = re.sub(r'/\*[\s\S]*?\*/', '', result)
    
    # 清理可能产生的多余空行
    result = re.sub(r'\n\s*\n\s*\n', '\n\n', result)
    
    return result.strip()


class FileCategory(str, Enum):
    """文件类别"""
    META = ".meta"
    PLANNING = ".planning"
    CUA = ".cua"
    DOWNLOADS = "downloads"
    OUTPUTS = "outputs"
    WORKSPACE = "workspace"
    LOGS = ".logs"
    CUA_NODE_LOGS = ".logs/cua_node"
    RAG_NODE_LOGS = ".logs/rag_node"
    DRAWING = "workspace/drawing"  # CAD 绘图工作区


@dataclass
class FileInfo:
    """文件信息"""
    name: str
    path: str  # 相对于 task_id 目录的路径
    size: int
    modified_time: str
    is_dir: bool
    category: Optional[str] = None
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TaskInfo:
    """任务信息"""
    task_id: str
    workflow_id: Optional[str]
    user_id: Optional[str]
    created_at: str
    updated_at: str
    status: str  # "running", "completed", "failed"
    name: Optional[str] = None
    description: Optional[str] = None
    
    def to_dict(self) -> dict:
        return asdict(self)


class ProjectManager:
    """
    项目文件管理器
    
    所有 Node/Agent 通过它来读写文件，确保所有文件都写入正确的 task 目录。
    """
    
    # 类变量：缓存已创建的 ProjectManager 实例
    _instances: Dict[str, "ProjectManager"] = {}
    
    def __init__(
        self,
        task_id: str,
        workflow_id: Optional[str] = None,
        user_id: Optional[str] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ):
        """
        初始化 ProjectManager
        
        Args:
            task_id: 任务 ID
            workflow_id: 工作流 ID
            user_id: 用户 ID
            name: 任务名称
            description: 任务描述
        """
        self.task_id = task_id
        self.workflow_id = workflow_id
        self.user_id = user_id
        self.name = name
        self.description = description
        
        # 获取项目根目录
        self._projects_root = os.getenv("PROJECTS_DIR")
        if not self._projects_root:
            # 默认在 backend/.projects 目录下
            backend_dir = os.path.dirname(
                os.path.dirname(
                    os.path.dirname(
                        os.path.dirname(os.path.abspath(__file__))
                    )
                )
            )
            self._projects_root = os.path.join(backend_dir, ".projects")
        
        self.root_dir = os.path.join(self._projects_root, task_id)
        
        # 创建目录结构
        self._ensure_structure()
        
        # 初始化或更新任务信息
        self._init_task_info()
        
        print(f"[ProjectManager] Initialized for task: {task_id}")
        print(f"[ProjectManager] Project directory: {self.root_dir}")
    
    @classmethod
    def get_or_create(
        cls,
        task_id: str,
        workflow_id: Optional[str] = None,
        user_id: Optional[str] = None,
        **kwargs,
    ) -> "ProjectManager":
        """
        获取或创建 ProjectManager 实例（单例模式，按 task_id）
        """
        if task_id not in cls._instances:
            cls._instances[task_id] = cls(
                task_id=task_id,
                workflow_id=workflow_id,
                user_id=user_id,
                **kwargs,
            )
        return cls._instances[task_id]
    
    @classmethod
    def create_new_task(
        cls,
        workflow_id: Optional[str] = None,
        user_id: Optional[str] = None,
        **kwargs,
    ) -> "ProjectManager":
        """
        创建新任务，自动生成 task_id
        """
        task_id = str(uuid.uuid4())
        return cls(
            task_id=task_id,
            workflow_id=workflow_id,
            user_id=user_id,
            **kwargs,
        )
    
    def _ensure_structure(self):
        """确保目录结构存在"""
        dirs = [
            self.root_dir,
            self.get_dir(FileCategory.META),
            self.get_dir(FileCategory.PLANNING),
            self.get_dir(FileCategory.CUA),
            self.get_dir(FileCategory.DOWNLOADS),
            self.get_dir(FileCategory.OUTPUTS),
            self.get_dir(FileCategory.WORKSPACE),
            self.get_dir(FileCategory.LOGS),
            self.get_dir(FileCategory.CUA_NODE_LOGS),
            self.get_dir(FileCategory.RAG_NODE_LOGS),
        ]
        for d in dirs:
            os.makedirs(d, exist_ok=True)
    
    def _init_task_info(self):
        """初始化或更新任务信息"""
        task_file = os.path.join(self.get_dir(FileCategory.META), "task.json")
        
        now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        
        if os.path.exists(task_file):
            # 更新 updated_at
            with open(task_file, "r", encoding="utf-8") as f:
                info = json.load(f)
            info["updated_at"] = now
            # 更新可能变化的字段
            if self.workflow_id:
                info["workflow_id"] = self.workflow_id
            if self.user_id:
                info["user_id"] = self.user_id
            if self.name:
                info["name"] = self.name
            if self.description:
                info["description"] = self.description
        else:
            # 创建新的任务信息
            info = TaskInfo(
                task_id=self.task_id,
                workflow_id=self.workflow_id,
                user_id=self.user_id,
                created_at=now,
                updated_at=now,
                status="running",
                name=self.name,
                description=self.description,
            ).to_dict()
        
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
    
    # ==================== 目录路径 ====================
    
    def get_dir(self, category: FileCategory) -> str:
        """获取指定类别的目录路径"""
        return os.path.join(self.root_dir, category.value)
    
    def get_meta_dir(self) -> str:
        return self.get_dir(FileCategory.META)
    
    def get_planning_dir(self) -> str:
        return self.get_dir(FileCategory.PLANNING)
    
    def get_cua_dir(self) -> str:
        return self.get_dir(FileCategory.CUA)
    
    def get_cua_node_logs_dir(self) -> str:
        return self.get_dir(FileCategory.CUA_NODE_LOGS)
    
    def get_rag_node_logs_dir(self) -> str:
        return self.get_dir(FileCategory.RAG_NODE_LOGS)
    
    def get_downloads_dir(self) -> str:
        return self.get_dir(FileCategory.DOWNLOADS)
    
    def get_outputs_dir(self) -> str:
        return self.get_dir(FileCategory.OUTPUTS)
    
    def get_workspace_dir(self) -> str:
        return self.get_dir(FileCategory.WORKSPACE)
    
    def get_logs_dir(self) -> str:
        return self.get_dir(FileCategory.LOGS)
    
    def get_drawing_dir(self) -> str:
        """获取绘图工作区目录"""
        return self.get_dir(FileCategory.DRAWING)
    
    # ==================== 文件操作 ====================
    
    def write_file(
        self,
        relative_path: str,
        content: Union[bytes, str],
        category: Optional[FileCategory] = None,
    ) -> str:
        """
        写入文件
        
        Args:
            relative_path: 相对路径（相对于 category 目录或 root_dir）
            content: 文件内容（bytes 或 str）
            category: 文件类别，如果提供则相对于该类别目录
        
        Returns:
            文件的绝对路径
        """
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        file_path = os.path.join(base_dir, relative_path)
        
        # 确保父目录存在
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # 写入文件
        mode = "wb" if isinstance(content, bytes) else "w"
        encoding = None if isinstance(content, bytes) else "utf-8"
        
        with open(file_path, mode, encoding=encoding) as f:
            f.write(content)
        
        print(f"[ProjectManager] Wrote file: {file_path}")
        
        # 更新 manifest
        self._update_manifest()
        
        return file_path
    
    def read_file(
        self,
        relative_path: str,
        category: Optional[FileCategory] = None,
        binary: bool = False,
    ) -> Union[bytes, str]:
        """
        读取文件
        
        Args:
            relative_path: 相对路径
            category: 文件类别
            binary: 是否以二进制模式读取
        
        Returns:
            文件内容
        """
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        file_path = os.path.join(base_dir, relative_path)
        
        mode = "rb" if binary else "r"
        encoding = None if binary else "utf-8"
        
        with open(file_path, mode, encoding=encoding) as f:
            return f.read()
    
    def delete_file(
        self,
        relative_path: str,
        category: Optional[FileCategory] = None,
    ) -> bool:
        """
        删除文件
        
        Args:
            relative_path: 相对路径
            category: 文件类别
        
        Returns:
            是否成功删除
        """
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        file_path = os.path.join(base_dir, relative_path)
        
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"[ProjectManager] Deleted file: {file_path}")
            self._update_manifest()
            return True
        return False
    
    def file_exists(
        self,
        relative_path: str,
        category: Optional[FileCategory] = None,
    ) -> bool:
        """检查文件是否存在"""
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        file_path = os.path.join(base_dir, relative_path)
        return os.path.exists(file_path)
    
    def get_file_path(
        self,
        relative_path: str,
        category: Optional[FileCategory] = None,
    ) -> str:
        """获取文件的绝对路径"""
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        return os.path.join(base_dir, relative_path)
    
    # ==================== 目录列表 ====================
    
    def list_files(
        self,
        subdir: str = "",
        category: Optional[FileCategory] = None,
        recursive: bool = False,
    ) -> List[FileInfo]:
        """
        列出目录中的文件
        
        Args:
            subdir: 子目录
            category: 文件类别
            recursive: 是否递归列出
        
        Returns:
            文件信息列表
        """
        if category:
            base_dir = self.get_dir(category)
        else:
            base_dir = self.root_dir
        
        target_dir = os.path.join(base_dir, subdir) if subdir else base_dir
        
        if not os.path.exists(target_dir):
            return []
        
        files = []
        
        if recursive:
            for root, dirs, filenames in os.walk(target_dir):
                for name in filenames:
                    file_path = os.path.join(root, name)
                    rel_path = os.path.relpath(file_path, self.root_dir)
                    files.append(self._get_file_info(file_path, rel_path))
                for name in dirs:
                    dir_path = os.path.join(root, name)
                    rel_path = os.path.relpath(dir_path, self.root_dir)
                    files.append(self._get_file_info(dir_path, rel_path))
        else:
            for name in os.listdir(target_dir):
                file_path = os.path.join(target_dir, name)
                rel_path = os.path.relpath(file_path, self.root_dir)
                files.append(self._get_file_info(file_path, rel_path))
        
        return files
    
    def _get_file_info(self, file_path: str, rel_path: str) -> FileInfo:
        """获取文件信息"""
        stat = os.stat(file_path)
        is_dir = os.path.isdir(file_path)
        
        # 判断类别
        category = None
        for cat in FileCategory:
            if rel_path.startswith(cat.value):
                category = cat.value
                break
        
        return FileInfo(
            name=os.path.basename(file_path),
            path=rel_path.replace("\\", "/"),  # 统一使用 /
            size=stat.st_size if not is_dir else 0,
            modified_time=datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%dT%H:%M:%SZ"),
            is_dir=is_dir,
            category=category,
        )
    
    # ==================== 元数据 ====================
    
    def _update_manifest(self):
        """更新文件清单"""
        files = self.list_files(recursive=True)
        manifest = {
            "task_id": self.task_id,
            "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "file_count": len([f for f in files if not f.is_dir]),
            "files": [f.to_dict() for f in files],
        }
        
        manifest_path = os.path.join(self.get_meta_dir(), "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
    
    def get_task_info(self) -> TaskInfo:
        """获取任务信息"""
        task_file = os.path.join(self.get_meta_dir(), "task.json")
        with open(task_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return TaskInfo(**data)
    
    def update_task_status(self, status: str):
        """更新任务状态"""
        task_file = os.path.join(self.get_meta_dir(), "task.json")
        with open(task_file, "r", encoding="utf-8") as f:
            info = json.load(f)
        
        info["status"] = status
        info["updated_at"] = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
    
    # ==================== CUA 相关便捷方法 ====================
    
    def get_cua_step_dir(self, step: int) -> str:
        """获取 CUA 步骤目录"""
        step_dir = os.path.join(self.get_cua_dir(), f"step{step:02d}")
        os.makedirs(step_dir, exist_ok=True)
        return step_dir
    
    def write_cua_screenshot(self, step: int, image_bytes: bytes) -> str:
        """保存 CUA 截图"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"image_{timestamp}.png"
        step_dir = self.get_cua_step_dir(step)
        file_path = os.path.join(step_dir, filename)
        
        with open(file_path, "wb") as f:
            f.write(image_bytes)
        
        print(f"[ProjectManager] Saved CUA screenshot: {file_path}")
        return file_path
    
    def write_cua_metadata(self, step: int, metadata: dict) -> str:
        """保存 CUA 元数据"""
        step_dir = self.get_cua_step_dir(step)
        file_path = os.path.join(step_dir, "metadata.json")
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print(f"[ProjectManager] Saved CUA metadata: {file_path}")
        return file_path
    
    def write_cua_runtime_memory(self, step: int, runtime_memory: dict) -> str:
        """保存 CUA 运行时记忆"""
        step_dir = self.get_cua_step_dir(step)
        file_path = os.path.join(step_dir, "runtime_memory.json")
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(runtime_memory, f, ensure_ascii=False, indent=2)
        
        print(f"[ProjectManager] Saved CUA runtime_memory: {file_path}")
        return file_path
    
    def write_cua_node_log(self, log_data: dict) -> str:
        """保存 CUA Node 日志到 .logs/cua_node/ 目录"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"cua_{timestamp}.json"
        file_path = os.path.join(self.get_cua_node_logs_dir(), filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, ensure_ascii=False, indent=2)
        
        print(f"[ProjectManager] Saved CUA node log: {file_path}")
        return file_path
    
    # ==================== CAD 绘图相关便捷方法 ====================
    
    def init_drawing_from_template(self, template_name: str, templates_dir: str) -> bool:
        """
        从模板目录初始化绘图工作副本
        
        Args:
            template_name: 模板名称 (如 "excavated_canal")
            templates_dir: 模板库根目录 (如 backend/data/drawing/_templates)
        
        Returns:
            是否成功初始化
        """
        import shutil
        
        template_path = os.path.join(templates_dir, template_name)
        drawing_dir = self.get_drawing_dir()
        
        print(f"[ProjectManager] Initializing drawing from template: {template_name}")
        print(f"[ProjectManager] Template path: {template_path}")
        print(f"[ProjectManager] Drawing dir: {drawing_dir}")
        
        if not os.path.exists(template_path):
            print(f"[ProjectManager] ERROR: Template not found: {template_path}")
            return False
        
        # 清空现有的绘图目录
        if os.path.exists(drawing_dir):
            shutil.rmtree(drawing_dir)
        os.makedirs(drawing_dir, exist_ok=True)
        
        # 复制模板文件
        for fname in os.listdir(template_path):
            if fname.endswith(".json"):
                src = os.path.join(template_path, fname)
                dst = os.path.join(drawing_dir, fname)
                shutil.copy2(src, dst)
                print(f"[ProjectManager] Copied: {fname}")
        
        # 记录使用的模板
        meta = {
            "template_name": template_name,
            "template_path": template_path,
            "initialized_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        meta_path = os.path.join(drawing_dir, "_template_meta.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        
        print(f"[ProjectManager] Drawing workspace initialized from template: {template_name}")
        return True
    
    def has_drawing_workspace(self) -> bool:
        """检查是否已有绘图工作副本"""
        drawing_dir = self.get_drawing_dir()
        if not os.path.exists(drawing_dir):
            return False
        # 检查是否有 JSON 文件
        json_files = [f for f in os.listdir(drawing_dir) if f.endswith(".json") and not f.startswith("_")]
        return len(json_files) > 0
    
    def read_drawing_files(self) -> Dict[str, Any]:
        """
        读取所有绘图 JSON 文件
        
        Returns:
            { "filename.json": {json_content}, ... }
        """
        drawing_dir = self.get_drawing_dir()
        result = {}
        
        if not os.path.exists(drawing_dir):
            return result
        
        for fname in sorted(os.listdir(drawing_dir)):
            if fname.endswith(".json") and not fname.startswith("_") and fname != "parameters.json":
                fpath = os.path.join(drawing_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        content = f.read()
                    
                    # 尝试直接解析
                    try:
                        result[fname] = json.loads(content)
                    except json.JSONDecodeError:
                        # 如果失败，尝试移除注释后再解析（LLM 有时会错误添加注释）
                        print(f"[ProjectManager] JSON parse error in {fname}, attempting to remove comments...")
                        cleaned_content = remove_json_comments(content)
                        result[fname] = json.loads(cleaned_content)
                        
                        # 保存清理后的内容
                        with open(fpath, "w", encoding="utf-8") as f:
                            json.dump(result[fname], f, ensure_ascii=False, indent=2)
                        print(f"[ProjectManager] Cleaned and saved {fname}")
                    
                    print(f"[ProjectManager] Read drawing file: {fname}")
                except Exception as e:
                    print(f"[ProjectManager] Error reading {fname}: {e}")
        
        return result
    
    def read_drawing_files_as_context(self) -> str:
        """
        读取所有绘图 JSON 文件作为 LLM 上下文字符串
        
        Returns:
            格式化的模板内容字符串
        """
        drawing_dir = self.get_drawing_dir()
        parts = []
        
        if not os.path.exists(drawing_dir):
            return ""
        
        for fname in sorted(os.listdir(drawing_dir)):
            if fname.endswith(".json") and not fname.startswith("_"):
                fpath = os.path.join(drawing_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        content = f.read().strip()
                        parts.append(f"{fname}:\n\n```json\n{content}\n```\n")
                except Exception as e:
                    print(f"[ProjectManager] Error reading {fname}: {e}")
        
        return "\n\n".join(parts).strip()
    
    def write_drawing_file(self, filename: str, content: Union[dict, str]) -> str:
        """
        写入绘图 JSON 文件
        
        Args:
            filename: 文件名 (如 "3_main_structure.json")
            content: JSON 内容 (dict) 或字符串
        
        Returns:
            文件绝对路径
        """
        drawing_dir = self.get_drawing_dir()
        os.makedirs(drawing_dir, exist_ok=True)
        
        file_path = os.path.join(drawing_dir, filename)
        
        if isinstance(content, dict):
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(content, f, ensure_ascii=False, indent=2)
        else:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
        
        print(f"[ProjectManager] Wrote drawing file: {file_path}")
        return file_path
    
    # ==================== 清理 ====================
    
    @classmethod
    def clear_instance(cls, task_id: str):
        """清除缓存的实例"""
        if task_id in cls._instances:
            del cls._instances[task_id]
    
    @classmethod
    def clear_all_instances(cls):
        """清除所有缓存的实例"""
        cls._instances.clear()

