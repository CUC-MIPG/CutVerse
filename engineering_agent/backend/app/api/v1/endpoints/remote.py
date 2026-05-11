"""
Remote API - 远程任务管理

提供手机/网页端远程控制 PC Agent 的 API：
- 提交任务（支持 SSE 流式响应）
- 获取待执行任务（PC 轮询）
- 获取待执行事件（PC 轮询 tool_call/client_request）
- 提交/查询任务结果
- 查询 PC 状态

架构说明（方案 A：SSE 流分叉）：
- Web 端调用 /remote/task (stream=true) → 返回 SSE 流（UI 事件）
- Backend 内部调用 AI Run → 获取完整 SSE 流
- Backend 分叉 SSE 流：
  - UI 事件 → 直接返回给 Web 端
  - tool_call/client_request → 存入 pending_events 队列
- Desktop 端轮询 /remote/pending-events/{task_id} → 获取 tool_call
- Desktop 执行后回调 /workflow/callback/{request_id}
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services.workflow import (
    WorkflowExecutor,
    WorkflowInteractionManager,
)
from app.services.workflow.event_adapter import create_adapter

router = APIRouter()


# ==================== 数据存储（内存，生产环境应使用 Redis）====================

# 任务队列: user_id -> [tasks]
task_queues: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

# 任务结果: task_id -> result
task_results: Dict[str, Dict[str, Any]] = {}

# PC 状态: user_id -> status
pc_statuses: Dict[str, Dict[str, Any]] = {}

# 待执行事件队列: task_id -> [events]（tool_call/client_request）
pending_events: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

# 任务状态: task_id -> {"streaming": bool, "completed": bool}
task_states: Dict[str, Dict[str, Any]] = {}


# ==================== 请求/响应模型 ====================

class RemoteTaskRequest(BaseModel):
    """提交远程任务请求"""
    message: str = Field(..., description="任务描述")
    user_id: str = Field(..., description="用户 ID")
    force: bool = Field(False, description="强制执行（即使 PC 忙碌）")
    stream: bool = Field(False, description="是否返回 SSE 流")
    # 可选字段
    workflow_id: Optional[str] = Field(None, description="工作流 ID")
    project_id: Optional[str] = Field(None, description="项目 ID")
    chat_id: Optional[str] = Field(None, description="聊天 ID")
    agent_mode: Optional[str] = Field(None, description="Agent 模式")


class RemoteTaskResponse(BaseModel):
    """提交远程任务响应"""
    task_id: Optional[str] = None
    status: str
    message: str
    pc_state: Optional[str] = None
    queued: bool = False


class TaskResultRequest(BaseModel):
    """任务结果请求"""
    success: bool = Field(..., description="是否成功")
    result: Optional[str] = Field(None, description="执行结果")
    error: Optional[str] = Field(None, description="错误信息")
    screenshot: Optional[str] = Field(None, description="截图 Base64")


# ==================== 辅助函数 ====================

def get_pc_status(user_id: str) -> Dict[str, Any]:
    """获取 PC 状态，不存在则创建默认状态"""
    if user_id not in pc_statuses:
        pc_statuses[user_id] = {
            "state": "idle",
            "current_task_id": None,
            "current_task_source": None,
            "current_task_message": None,
            "started_at": None,
            "last_heartbeat": None,
        }
    return pc_statuses[user_id]


def is_pc_online(user_id: str) -> bool:
    """检查 PC 是否在线（30秒内有心跳）"""
    status = get_pc_status(user_id)
    last_hb = status.get("last_heartbeat")
    if not last_hb:
        return False
    try:
        last_hb_time = datetime.fromisoformat(last_hb)
        return (datetime.now() - last_hb_time).total_seconds() < 30
    except:
        return False


# UI 事件类型（发送给 Web 端显示）
UI_EVENT_TYPES = {
    "text", "error", "token",
    "tool_start", "tool_delta", "tool_end",
    "cua_start", "cua_delta", "cua_update", "cua_end",
    "node_start", "node_update", "node_end", "node_complete",
    "workflow_start", "workflow_complete", "workflow_completed", "workflow_progress",
    "screenshot_received", "screenshot_updated",
    "action_completed", "action_failed", "action_pending",
    "project_info", "planner_complete", "status",
}

# 需要 Desktop 执行的事件类型
EXECUTION_EVENT_TYPES = {"tool_call", "client_request"}

# 内部事件类型（不发送给前端）
INTERNAL_EVENT_TYPES = {"_internal_screenshot_result", "_internal_action_result"}


# ==================== API 端点 ====================

@router.post("/remote/task")
async def submit_remote_task(request: RemoteTaskRequest):
    """
    📱 手机/网页端调用: 提交远程任务
    
    支持两种模式：
    1. stream=false（默认）：返回 JSON，任务加入队列等待 PC 执行
    2. stream=true：返回 SSE 流，实时显示 UI 事件
    
    SSE 流分叉架构：
    - UI 事件 → 直接返回给 Web 端
    - tool_call/client_request → 存入 pending_events 队列，等待 Desktop 轮询
    """
    status = get_pc_status(request.user_id)

    # 检查 PC 是否在线
    if not is_pc_online(request.user_id):
        if request.stream:
            # SSE 模式下返回错误事件
            async def error_generator():
                yield json.dumps({
                    "type": "error",
                    "message": "❌ PC 离线，请确保电脑上的软件正在运行"
                }) + "\n"
            return StreamingResponse(error_generator(), media_type="text/event-stream")
        
        return RemoteTaskResponse(
            status="error",
            message="❌ PC 离线，请确保电脑上的软件正在运行",
            pc_state="offline"
        )

    # 检查是否正在手动操作
    if status.get("state") == "local_user" and not request.force:
        if request.stream:
            async def error_generator():
                yield json.dumps({
                    "type": "error",
                    "message": "🖱️ 用户正在手动操作电脑，请稍后再试"
                }) + "\n"
            return StreamingResponse(error_generator(), media_type="text/event-stream")
        
        return RemoteTaskResponse(
            status="rejected",
            message="🖱️ 用户正在手动操作电脑，请稍后再试",
            pc_state=status.get("state")
        )

    # 检查是否正在执行本地任务
    if status.get("state") == "busy_local" and not request.force:
        if request.stream:
            async def error_generator():
                yield json.dumps({
                    "type": "error",
                    "message": "💻 正在执行本地任务，请等待完成后再发送"
                }) + "\n"
            return StreamingResponse(error_generator(), media_type="text/event-stream")
        
        return RemoteTaskResponse(
            status="rejected",
            message=f"💻 正在执行本地任务，请等待完成后再发送",
            pc_state=status.get("state")
        )

    # 创建任务
    task_id = str(uuid.uuid4())
    task = {
        "task_id": task_id,
        "message": request.message,
        "user_id": request.user_id,
        "source": "remote",
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "workflow_id": request.workflow_id,
        "project_id": request.project_id,
        "chat_id": request.chat_id,
    }

    task_queues[request.user_id].append(task)
    
    # 初始化任务状态
    task_states[task_id] = {"streaming": request.stream, "completed": False}

    # 如果是 SSE 模式，立即开始执行并返回流
    if request.stream:
        # 更新 PC 状态
        status["state"] = "busy_remote"
        status["current_task_id"] = task_id
        status["current_task_source"] = "remote"
        status["current_task_message"] = request.message[:50]
        status["started_at"] = datetime.now().isoformat()
        task["status"] = "streaming"
        
        return StreamingResponse(
            stream_workflow_with_fork(task_id, request),
            media_type="text/event-stream"
        )

    # 非 SSE 模式：检查是否需要排队
    if status.get("state") == "busy_remote":
        pending_count = len([t for t in task_queues[request.user_id] if t["status"] == "pending"])
        return RemoteTaskResponse(
            task_id=task_id,
            status="queued",
            message=f"📋 任务已加入队列，排在第 {pending_count} 位",
            pc_state=status.get("state"),
            queued=True
        )

    return RemoteTaskResponse(
        task_id=task_id,
        status="pending",
        message="✅ 任务已提交，等待 PC 执行",
        pc_state=status.get("state")
    )


async def stream_workflow_with_fork(task_id: str, request: RemoteTaskRequest):
    """
    执行工作流并分叉 SSE 流
    
    - UI 事件 → yield 给 Web 端
    - tool_call/client_request → 存入 pending_events 队列
    """
    try:
        # 创建执行器和交互管理器
        executor = WorkflowExecutor()
        interaction_manager = WorkflowInteractionManager()
        adapter = create_adapter()
        
        # 发送任务开始事件
        yield json.dumps({
            "type": "task_start",
            "task_id": task_id,
            "message": request.message,
        }) + "\n"
        
        # 执行工作流
        async for event in executor.execute(
            workflow_id=request.workflow_id or "default_workflow",
            user_input=request.message,
            workflow_run_id=task_id,
            user_id=request.user_id,
            interaction_manager=interaction_manager,
            chat_id=request.chat_id,
            project_id=request.project_id,
        ):
            event_type = event.get("type", "unknown")
            
            # 跳过内部事件
            if event_type in INTERNAL_EVENT_TYPES:
                continue
            
            # 转换事件格式
            adapted_events = adapter.adapt(event)
            
            for adapted_event in adapted_events:
                adapted_type = adapted_event.get("type", "unknown")
                
                # 跳过内部事件
                if adapted_type in INTERNAL_EVENT_TYPES:
                    continue
                
                # ==================== 分叉逻辑 ====================
                
                # 需要 Desktop 执行的事件 → 存入队列
                if adapted_type in EXECUTION_EVENT_TYPES:
                    print(f"[Remote API] 📤 存入 pending_events: type={adapted_type}, task_id={task_id}")
                    pending_events[task_id].append(adapted_event)
                    
                    # 同时也发送给 Web 端（让 Web 知道正在等待执行）
                    # 但标记为 "waiting_for_desktop"
                    notification_event = {
                        "type": "execution_pending",
                        "event_type": adapted_type,
                        "event_id": adapted_event.get("id") or adapted_event.get("requestId"),
                    }
                    yield json.dumps(notification_event) + "\n"
                    continue
                
                # UI 事件 → 直接发送给 Web 端
                if adapted_type in UI_EVENT_TYPES:
                    yield json.dumps(adapted_event) + "\n"
                    
                    # 检查是否完成
                    if adapted_type in ("workflow_complete", "workflow_completed"):
                        task_states[task_id]["completed"] = True
                    continue
                
                # 未知事件类型，记录日志并发送
                print(f"[Remote API] ⚠️ 未知事件类型: {adapted_type}")
                yield json.dumps(adapted_event) + "\n"
        
        # 发送完成事件
        if not task_states.get(task_id, {}).get("completed"):
            yield json.dumps({"type": "workflow_complete"}) + "\n"
            task_states[task_id]["completed"] = True
        
        # 更新任务状态
        for user_id, tasks in task_queues.items():
            for task in tasks:
                if task["task_id"] == task_id:
                    task["status"] = "completed"
                    # 重置 PC 状态
                    pc_status = get_pc_status(user_id)
                    if pc_status.get("current_task_id") == task_id:
                        pc_status["state"] = "idle"
                        pc_status["current_task_id"] = None
                        pc_status["current_task_source"] = None
                        pc_status["current_task_message"] = None
                        pc_status["started_at"] = None
                    break
        
    except Exception as e:
        print(f"[Remote API] ❌ 工作流执行失败: {e}")
        import traceback
        traceback.print_exc()
        yield json.dumps({
            "type": "error",
            "message": f"工作流执行失败: {str(e)}"
        }) + "\n"


@router.get("/remote/pending-events/{task_id}")
async def get_pending_events(task_id: str):
    """
    🖥️ Desktop 端调用: 获取待执行的事件（tool_call/client_request）
    
    Desktop 轮询此接口获取需要执行的事件
    """
    events = pending_events.get(task_id, [])
    
    if events:
        # 取出第一个事件（FIFO）
        event = events.pop(0)
        print(f"[Remote API] 📥 Desktop 获取事件: type={event.get('type')}, task_id={task_id}")
        return {"event": event, "has_more": len(events) > 0}
    
    return {"event": None, "has_more": False}


@router.get("/remote/pending-tasks/{user_id}")
async def get_pending_tasks(user_id: str):
    """
    🖥️ PC Frontend 调用: 获取待执行的任务
    
    PC 定期轮询此接口获取远程任务
    注意：如果任务是 streaming 模式，不返回任务本身（由 pending-events 处理）
    """
    status = get_pc_status(user_id)

    # 更新心跳
    status["last_heartbeat"] = datetime.now().isoformat()

    # 如果 PC 正忙，不返回新任务
    if status.get("state") in ["busy_local", "busy_remote", "local_user"]:
        # 但是返回当前任务的 pending events（如果有）
        current_task_id = status.get("current_task_id")
        if current_task_id and pending_events.get(current_task_id):
            return {
                "tasks": [],
                "reason": f"PC is {status.get('state')}",
                "has_pending_events": True,
                "current_task_id": current_task_id,
            }
        return {"tasks": [], "reason": f"PC is {status.get('state')}"}

    tasks = task_queues.get(user_id, [])
    pending = [t for t in tasks if t["status"] == "pending"]

    # 只返回第一个非 streaming 的任务（streaming 任务由 pending-events 处理）
    for task in pending:
        task_state = task_states.get(task["task_id"], {})
        if task_state.get("streaming"):
            # streaming 任务不返回，但更新状态
            continue
        
        task["status"] = "picked"
        # 更新 PC 状态
        status["state"] = "busy_remote"
        status["current_task_id"] = task["task_id"]
        status["current_task_source"] = "remote"
        status["current_task_message"] = task["message"][:50]
        status["started_at"] = datetime.now().isoformat()
        return {"tasks": [task]}

    return {"tasks": []}


@router.post("/remote/result/{task_id}")
async def submit_task_result(task_id: str, request: TaskResultRequest):
    """
    🖥️ PC Frontend 调用: 提交任务执行结果
    """
    task_results[task_id] = {
        "success": request.success,
        "result": request.result,
        "error": request.error,
        "screenshot": request.screenshot,
        "completed_at": datetime.now().isoformat(),
    }

    # 查找并更新任务状态
    for user_id, tasks in task_queues.items():
        for task in tasks:
            if task["task_id"] == task_id:
                task["status"] = "completed" if request.success else "error"
                # 重置 PC 状态
                status = get_pc_status(user_id)
                if status.get("current_task_id") == task_id:
                    status["state"] = "idle"
                    status["current_task_id"] = None
                    status["current_task_source"] = None
                    status["current_task_message"] = None
                    status["started_at"] = None
                break

    return {"status": "ok"}


@router.get("/remote/result/{task_id}")
async def get_task_result(task_id: str):
    """
    📱 手机/网页端调用: 查询任务结果
    """
    if task_id not in task_results:
        return {"status": "pending", "result": None}

    return {"status": "completed", "result": task_results[task_id]}


@router.get("/remote/status/{user_id}")
async def get_user_status(user_id: str):
    """
    📱 手机端调用: 查询用户任务统计
    """
    tasks = task_queues.get(user_id, [])
    return {
        "pending_count": len([t for t in tasks if t["status"] == "pending"]),
        "running_count": len([t for t in tasks if t["status"] in ("picked", "streaming")]),
        "completed_count": len([t for t in tasks if t["status"] == "completed"]),
        "total_count": len(tasks),
    }


@router.get("/remote/pc-status/{user_id}")
async def get_pc_status_api(user_id: str):
    """
    📱🖥️ 查询 PC 当前状态
    """
    status = get_pc_status(user_id)
    is_online = is_pc_online(user_id)

    return {
        "state": status.get("state", "idle") if is_online else "offline",
        "current_task_id": status.get("current_task_id"),
        "current_task_source": status.get("current_task_source"),
        "current_task_message": status.get("current_task_message"),
        "started_at": status.get("started_at"),
        "is_online": is_online,
        "is_busy": status.get("state") in ["busy_local", "busy_remote"],
        "is_available_for_remote": is_online and status.get("state") == "idle",
    }


@router.post("/remote/pc-status/{user_id}")
async def update_pc_status(
    user_id: str,
    state: str,
    task_id: Optional[str] = None,
    source: Optional[str] = None,
    message: Optional[str] = None
):
    """
    🖥️ PC Frontend 调用: 更新自身状态
    """
    valid_states = ["idle", "busy_local", "busy_remote", "local_user", "paused"]
    if state not in valid_states:
        raise HTTPException(status_code=400, detail=f"Invalid state: {state}")

    status = get_pc_status(user_id)
    status["state"] = state
    status["last_heartbeat"] = datetime.now().isoformat()

    if state in ["busy_local", "busy_remote"]:
        status["current_task_id"] = task_id
        status["current_task_source"] = source
        status["current_task_message"] = message
        status["started_at"] = datetime.now().isoformat()
    elif state == "idle":
        status["current_task_id"] = None
        status["current_task_source"] = None
        status["current_task_message"] = None
        status["started_at"] = None

    return {"status": "ok", "current_state": state}


@router.post("/remote/heartbeat/{user_id}")
async def pc_heartbeat(user_id: str):
    """
    🖥️ PC Frontend 定期心跳，表示在线
    """
    status = get_pc_status(user_id)
    status["last_heartbeat"] = datetime.now().isoformat()
    return {"status": "ok"}
