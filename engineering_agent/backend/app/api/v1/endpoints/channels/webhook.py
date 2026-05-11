"""
通用 Webhook API

支持任意平台通过 HTTP 请求触发远程任务。

使用方式：
1. 获取 API Token
2. 发送 POST 请求到 /api/v1/channels/webhook/task

适用场景：
- IFTTT / Zapier 集成
- iOS 快捷指令
- 自定义脚本
- 其他不支持的社交平台
"""

import os
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Header, Depends
from pydantic import BaseModel, Field

from app.api.v1.endpoints.remote import (
    task_queues,
    task_states,
    task_results,
    get_pc_status,
    is_pc_online,
)

router = APIRouter(prefix="/channels/webhook", tags=["Webhook"])


# ==================== 认证 ====================

def verify_api_token(authorization: Optional[str] = Header(None)) -> str:
    """
    验证 API Token
    
    支持两种格式：
    - Bearer <token>
    - 直接传 token
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authorization header")
    
    token = authorization
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    
    # TODO: 从数据库验证 token 并获取 user_id
    # 暂时简单处理：token 格式为 "user_id:secret"
    if ":" not in token:
        raise HTTPException(status_code=401, detail="Invalid token format")
    
    user_id, secret = token.split(":", 1)
    
    # TODO: 验证 secret
    # 暂时跳过验证
    
    return user_id


# ==================== 请求/响应模型 ====================

class WebhookTaskRequest(BaseModel):
    """Webhook 任务请求"""
    message: str = Field(..., description="任务描述", min_length=1, max_length=2000)
    
    # 可选参数
    workflow_id: Optional[str] = Field(None, description="工作流 ID")
    project_id: Optional[str] = Field(None, description="项目 ID")
    priority: int = Field(0, description="优先级（0=普通，1=高）")
    
    # 元数据
    source: str = Field("webhook", description="来源标识")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="自定义元数据")


class WebhookTaskResponse(BaseModel):
    """Webhook 任务响应"""
    task_id: str
    status: str
    message: str
    
    # PC 状态
    pc_online: bool
    pc_state: Optional[str] = None


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    task_id: str
    status: str
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


# ==================== API 端点 ====================

@router.post("/task", response_model=WebhookTaskResponse)
async def submit_webhook_task(
    request: WebhookTaskRequest,
    user_id: str = Depends(verify_api_token),
):
    """
    通过 Webhook 提交远程任务
    
    认证方式：在 Authorization header 中传递 API Token
    
    示例：
    ```
    curl -X POST https://your-domain.com/api/v1/channels/webhook/task \\
      -H "Authorization: Bearer your_user_id:your_secret" \\
      -H "Content-Type: application/json" \\
      -d '{"message": "打开浏览器搜索天气"}'
    ```
    """
    status = get_pc_status(user_id)
    is_online = is_pc_online(user_id)
    
    # 检查 PC 是否在线
    if not is_online:
        return WebhookTaskResponse(
            task_id="",
            status="error",
            message="PC 离线，请确保电脑上的软件正在运行",
            pc_online=False,
        )
    
    # 检查 PC 状态
    pc_state = status.get("state", "idle")
    if pc_state in ["busy_local", "local_user"]:
        return WebhookTaskResponse(
            task_id="",
            status="rejected",
            message=f"PC 正忙 ({pc_state})，请稍后重试",
            pc_online=True,
            pc_state=pc_state,
        )
    
    # 创建任务
    task_id = str(uuid.uuid4())
    task = {
        "task_id": task_id,
        "message": request.message,
        "user_id": user_id,
        "source": f"webhook:{request.source}",
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "workflow_id": request.workflow_id,
        "project_id": request.project_id,
        "priority": request.priority,
        "metadata": request.metadata,
    }
    
    task_queues[user_id].append(task)
    task_states[task_id] = {"streaming": False, "completed": False}
    
    # 如果 PC 空闲且是远程任务，检查是否需要排队
    queued = False
    if pc_state == "busy_remote":
        pending_count = len([t for t in task_queues[user_id] if t["status"] == "pending"])
        queued = pending_count > 1
    
    return WebhookTaskResponse(
        task_id=task_id,
        status="queued" if queued else "pending",
        message=f"任务已提交" + (f"，排在第 {pending_count} 位" if queued else ""),
        pc_online=True,
        pc_state=pc_state,
    )


@router.get("/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    user_id: str = Depends(verify_api_token),
):
    """
    查询任务状态
    
    返回任务的当前状态和执行结果（如果已完成）。
    """
    # 查找任务
    task = None
    for tasks in task_queues.values():
        for t in tasks:
            if t["task_id"] == task_id:
                task = t
                break
        if task:
            break
    
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    # 检查权限
    if task.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="无权访问此任务")
    
    # 获取结果
    result = task_results.get(task_id)
    
    return TaskStatusResponse(
        task_id=task_id,
        status=task.get("status", "unknown"),
        created_at=task.get("created_at"),
        completed_at=result.get("completed_at") if result else None,
        result=result,
    )


@router.get("/pc-status")
async def get_pc_status_webhook(user_id: str = Depends(verify_api_token)):
    """
    查询 PC 状态
    
    返回当前 PC 的在线状态和工作状态。
    """
    status = get_pc_status(user_id)
    is_online = is_pc_online(user_id)
    
    return {
        "online": is_online,
        "state": status.get("state", "idle") if is_online else "offline",
        "current_task_id": status.get("current_task_id"),
        "current_task_message": status.get("current_task_message"),
        "last_heartbeat": status.get("last_heartbeat"),
    }


# ==================== Token 管理 ====================

class GenerateTokenRequest(BaseModel):
    """生成 Token 请求"""
    user_id: str
    name: str = "default"
    expires_in_days: int = 365


class GenerateTokenResponse(BaseModel):
    """生成 Token 响应"""
    token: str
    expires_at: str


@router.post("/token/generate", response_model=GenerateTokenResponse)
async def generate_api_token(request: GenerateTokenRequest):
    """
    生成 API Token
    
    注意：生产环境应添加适当的认证和权限检查。
    """
    import secrets
    from datetime import timedelta
    
    # 生成随机 secret
    secret = secrets.token_urlsafe(32)
    
    # 计算过期时间
    expires_at = datetime.now() + timedelta(days=request.expires_in_days)
    
    # TODO: 保存到数据库
    
    # 返回 token（格式：user_id:secret）
    token = f"{request.user_id}:{secret}"
    
    return GenerateTokenResponse(
        token=token,
        expires_at=expires_at.isoformat(),
    )


# ==================== 快捷集成 ====================

@router.post("/shortcuts/ios")
async def ios_shortcuts_endpoint(
    message: str,
    user_id: str = Depends(verify_api_token),
):
    """
    iOS 快捷指令专用端点
    
    简化参数，方便在快捷指令中使用。
    
    在快捷指令中配置：
    1. 添加「获取 URL 内容」操作
    2. URL: https://your-domain.com/api/v1/channels/webhook/shortcuts/ios?message=你的指令
    3. 方法: POST
    4. 请求头: Authorization: Bearer your_token
    """
    request = WebhookTaskRequest(message=message, source="ios_shortcuts")
    
    result = await submit_webhook_task(request, user_id)
    
    # 返回简化响应
    if result.status == "error":
        return {"success": False, "message": result.message}
    
    return {
        "success": True,
        "message": "任务已提交",
        "task_id": result.task_id,
    }
