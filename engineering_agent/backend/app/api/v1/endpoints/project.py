"""
Project API - 项目文件管理接口

提供对项目文件的 CRUD 操作，供前端访问和编辑项目文件。

.projects/
└── {task_id}/                          # 任务根目录
    ├── .meta/                          # 元数据目录
    │   ├── task.json                   # 任务基本信息（创建时间、状态、用户等）
    │   └── manifest.json               # 文件清单（用于前端快速列出文件）
    │
    ├── .planning/                      # AI Planning 产物
    │   ├── todo.md                     # AI 生成的任务计划
    │   └── workflow.json               # 生成的工作流配置
    │
    ├── .cua/                           # CUA 操作记录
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
    ├── workspace/                      # 工作区
    │   ├── main.py
    │   ├── config.json
    │   └── ...
    │
    └── .logs/                          # 运行日志
        ├── agent.log
        ├── workflow.log
        └── api_logs/                   # OpenAI API 日志
            ├── cua_20251128_xxx.json
            └── ...

"""

import os
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app.services.project import ProjectManager
from app.services.project.manager import FileCategory, FileInfo, TaskInfo

router = APIRouter()


# ==================== Schemas ====================

class TaskCreateRequest(BaseModel):
    """创建任务请求"""
    workflow_id: Optional[str] = None
    user_id: Optional[str] = None
    name: Optional[str] = None
    description: Optional[str] = None


class TaskCreateResponse(BaseModel):
    """创建任务响应"""
    task_id: str
    root_dir: str


class FileWriteRequest(BaseModel):
    """写入文件请求"""
    content: str
    category: Optional[str] = None


class TaskListItem(BaseModel):
    """任务列表项"""
    task_id: str
    name: Optional[str]
    status: str
    created_at: str
    updated_at: str


# ==================== Task APIs ====================

@router.post("/tasks", response_model=TaskCreateResponse)
async def create_task(request: TaskCreateRequest):
    """
    创建新任务
    
    Returns:
        task_id 和项目目录路径
    """
    project = ProjectManager.create_new_task(
        workflow_id=request.workflow_id,
        user_id=request.user_id,
        name=request.name,
        description=request.description,
    )
    return TaskCreateResponse(
        task_id=project.task_id,
        root_dir=project.root_dir,
    )


@router.get("/tasks")
async def list_tasks(
    user_id: Optional[str] = Query(None, description="按用户 ID 过滤"),
    limit: int = Query(50, description="返回数量限制"),
):
    """
    列出所有任务
    
    Returns:
        任务列表
    """
    projects_dir = os.getenv("PROJECTS_DIR")
    if not projects_dir:
        backend_dir = os.path.dirname(
            os.path.dirname(
                os.path.dirname(
                    os.path.dirname(os.path.abspath(__file__))
                )
            )
        )
        projects_dir = os.path.join(backend_dir, ".projects")
    
    if not os.path.exists(projects_dir):
        return {"tasks": []}
    
    tasks = []
    for task_id in os.listdir(projects_dir):
        task_dir = os.path.join(projects_dir, task_id)
        if not os.path.isdir(task_dir):
            continue
        
        task_file = os.path.join(task_dir, ".meta", "task.json")
        if os.path.exists(task_file):
            import json
            with open(task_file, "r", encoding="utf-8") as f:
                info = json.load(f)
            
            # 按 user_id 过滤
            if user_id and info.get("user_id") != user_id:
                continue
            
            tasks.append({
                "task_id": info.get("task_id", task_id),
                "name": info.get("name"),
                "status": info.get("status", "unknown"),
                "created_at": info.get("created_at", ""),
                "updated_at": info.get("updated_at", ""),
                "user_id": info.get("user_id"),
                "workflow_id": info.get("workflow_id"),
            })
    
    # 按更新时间排序（最新的在前）
    tasks.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    
    return {"tasks": tasks[:limit]}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str):
    """
    获取任务详情
    
    Returns:
        任务信息
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        info = project.get_task_info()
        return {
            "task_id": info.task_id,
            "workflow_id": info.workflow_id,
            "user_id": info.user_id,
            "name": info.name,
            "description": info.description,
            "status": info.status,
            "created_at": info.created_at,
            "updated_at": info.updated_at,
            "root_dir": project.root_dir,
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Task not found: {e}")


@router.put("/tasks/{task_id}/status")
async def update_task_status(task_id: str, status: str = Query(...)):
    """
    更新任务状态
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        project.update_task_status(status)
        return {"message": "Status updated", "status": status}
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Task not found: {e}")


# ==================== File APIs ====================

@router.get("/tasks/{task_id}/files")
async def list_files(
    task_id: str,
    path: str = Query("", description="子目录路径"),
    category: Optional[str] = Query(None, description="文件类别"),
    recursive: bool = Query(False, description="是否递归列出"),
):
    """
    列出任务目录中的文件
    
    Returns:
        文件列表
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        
        cat = FileCategory(category) if category else None
        files = project.list_files(subdir=path, category=cat, recursive=recursive)
        
        return {
            "task_id": task_id,
            "path": path,
            "files": [f.to_dict() for f in files],
        }
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Error listing files: {e}")


@router.get("/tasks/{task_id}/files/{file_path:path}")
async def get_file(
    task_id: str,
    file_path: str,
    download: bool = Query(False, description="是否下载文件"),
):
    """
    获取文件内容
    
    - 对于文本文件，返回 JSON 格式的内容
    - 对于二进制文件或 download=true，返回文件下载
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        abs_path = project.get_file_path(file_path)
        
        if not os.path.exists(abs_path):
            raise HTTPException(status_code=404, detail="File not found")
        
        if os.path.isdir(abs_path):
            raise HTTPException(status_code=400, detail="Path is a directory")
        
        # 检查文件类型
        _, ext = os.path.splitext(file_path)
        text_extensions = {'.txt', '.md', '.json', '.py', '.js', '.ts', '.html', '.css', '.xml', '.yaml', '.yml', '.log'}
        
        if download or ext.lower() not in text_extensions:
            # 返回文件下载
            return FileResponse(
                abs_path,
                filename=os.path.basename(file_path),
            )
        else:
            # 返回文本内容
            content = project.read_file(file_path)
            return {
                "task_id": task_id,
                "path": file_path,
                "content": content,
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error reading file: {e}")


@router.put("/tasks/{task_id}/files/{file_path:path}")
async def write_file(
    task_id: str,
    file_path: str,
    request: FileWriteRequest,
):
    """
    写入文件内容
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        
        cat = FileCategory(request.category) if request.category else None
        saved_path = project.write_file(file_path, request.content, category=cat)
        
        return {
            "message": "File written",
            "task_id": task_id,
            "path": file_path,
            "saved_path": saved_path,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error writing file: {e}")


@router.post("/tasks/{task_id}/files/{file_path:path}/upload")
async def upload_file(
    task_id: str,
    file_path: str,
    file: UploadFile = File(...),
    category: Optional[str] = Query(None),
):
    """
    上传文件
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        
        content = await file.read()
        cat = FileCategory(category) if category else None
        saved_path = project.write_file(file_path, content, category=cat)
        
        return {
            "message": "File uploaded",
            "task_id": task_id,
            "path": file_path,
            "saved_path": saved_path,
            "size": len(content),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading file: {e}")


@router.delete("/tasks/{task_id}/files/{file_path:path}")
async def delete_file(
    task_id: str,
    file_path: str,
    category: Optional[str] = Query(None),
):
    """
    删除文件
    """
    try:
        project = ProjectManager.get_or_create(task_id)
        
        cat = FileCategory(category) if category else None
        success = project.delete_file(file_path, category=cat)
        
        if success:
            return {"message": "File deleted", "path": file_path}
        else:
            raise HTTPException(status_code=404, detail="File not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting file: {e}")


# ==================== Category Shortcuts ====================

@router.get("/tasks/{task_id}/cua")
async def list_cua_files(task_id: str, recursive: bool = Query(True)):
    """列出 CUA 相关文件"""
    return await list_files(task_id, category="cua", recursive=recursive)


@router.get("/tasks/{task_id}/planning")
async def list_planning_files(task_id: str):
    """列出 Planning 相关文件"""
    return await list_files(task_id, category="planning")


@router.get("/tasks/{task_id}/outputs")
async def list_output_files(task_id: str):
    """列出输出文件"""
    return await list_files(task_id, category="outputs")


@router.get("/tasks/{task_id}/downloads")
async def list_download_files(task_id: str):
    """列出下载的文件"""
    return await list_files(task_id, category="downloads")

