"""
Workflow API 端点

提供基于 JSON 配置的工作流执行和优化功能
支持 V2 消息格式（message-schema-v2.md）
"""

import json
import traceback
import datetime
import time
import logging
import uuid
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services.workflow.user_keys import verify_user_token, fetch_user_api_keys

logger = logging.getLogger(__name__)

from app.services.workflow import (
    WorkflowExecutor,
    WorkflowInteractionManager,
)
from app.services.workflow.event_adapter import create_adapter


# ===== 消息落盘功能 =====
MESSAGE_LOG_DIR = Path("/tmp/workflow_messages")


def _log_callback_to_file(request_id: str, request_data: dict, result_data: dict):
    """将 callback 请求落盘"""
    try:
        MESSAGE_LOG_DIR.mkdir(parents=True, exist_ok=True)
        today = datetime.datetime.now().strftime("%Y%m%d")
        log_file = MESSAGE_LOG_DIR / f"callbacks_{today}.jsonl"
        
        log_entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "request_id": request_id,
            "request_data": request_data,
            "result_data": _sanitize_for_log(result_data),
        }
        
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False, default=str) + "\n")
    except Exception as e:
        print(f"[Callback Log] 落盘失败: {e}")


def _sanitize_for_log(data: Any) -> Any:
    """清理数据，移除过大的 base64 字段"""
    if isinstance(data, dict):
        result = {}
        for key, value in data.items():
            if key in ("screenshot", "screenshot_base64", "image_base64", "image"):
                if isinstance(value, str) and len(value) > 100:
                    result[key] = f"<base64_image, length={len(value)}>"
                else:
                    result[key] = value
            else:
                result[key] = _sanitize_for_log(value)
        return result
    elif isinstance(data, list):
        return [_sanitize_for_log(item) for item in data]
    else:
        return data

router = APIRouter()


# ==================== Request/Response Models ====================

class WorkflowCallbackRequest(BaseModel):
    """工作流回调请求"""
    result: Optional[Any] = Field(None, description="客户端执行结果")
    status: str = Field("success", description="执行状态: success/error")
    error: Optional[str] = Field(None, description="错误信息")


class AttachedFileInfo(BaseModel):
    """附加文件信息"""
    path: str = Field(..., description="文件相对路径")
    name: str = Field(..., description="文件名")
    type: str = Field(..., description="类型: file 或 folder")


class AttachedImageInfo(BaseModel):
    """附加图片信息"""
    name: str = Field(..., description="图片名")
    base64: str = Field(..., description="图片 base64 数据（可含 data URI 前缀）")
    mime_type: Optional[str] = Field(None, description="图片 MIME 类型")


class WorkflowExecuteRequest(BaseModel):
    """执行工作流请求"""
    message: str = Field(..., description="用户输入")
    workflow_json: Optional[str] = Field(None, description="工作流 JSON 配置（可选）")
    # ====== Supabase 交互字段（前端透传）======
    project_id: Optional[str] = Field(None, description="Supabase Project ID（uuid）")
    chat_id: Optional[str] = Field(None, description="Supabase Chat ID（uuid）")
    workflow_id: Optional[str] = Field(None, description="用户选择的 Workflow ID")
    workflow_run_id: Optional[str] = Field(None, description="工作流执行实例 ID")
    user_id: Optional[str] = Field(None, description="用户 ID")
    # AI_Run 集成参数
    use_ai_run_cua: bool = Field(False, description="CUA步骤是否使用 AI_Run 后端")
    ai_run_url: Optional[str] = Field(None, description="AI_Run 服务 URL")
    # 附加文件（用户在聊天中添加的文件/文件夹）
    attached_files: Optional[list[AttachedFileInfo]] = Field(None, description="附加的文件/文件夹列表")
    # 附加图片（用户在聊天中上传/粘贴）
    attached_images: Optional[list[AttachedImageInfo]] = Field(None, description="附加图片列表（base64）")
    # API Key source preference
    api_key_source: Optional[dict] = Field(None, description="API key source config: {default: 'official'|'own'}")


# ==================== API Endpoints ====================

@router.post("/workflow/callback/{request_id}")
async def workflow_callback(request_id: str, request: WorkflowCallbackRequest):
    """
    接收客户端回调结果

    用于在远程执行模式下，客户端（Frontend/LocalEngine）将执行结果返回给服务端
    """
    # ===== 性能监测：记录回调请求到达时间 =====
    perf_callback_start = time.time()
    perf_callback_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    
    # 计算请求体大小（用于分析网络传输）
    result_size_kb = 0
    if request.result and isinstance(request.result, dict):
        try:
            result_size_kb = len(json.dumps(request.result)) / 1024
        except:
            pass
    
    print(f"[PERF_CALLBACK] 📥 收到回调请求 [时间: {perf_callback_time_str}] request_id={request_id[:12]}... [body_size: {result_size_kb:.1f}KB]")
    
    manager = WorkflowInteractionManager()

    # 调试：打印收到的原始数据
    print(f"[Callback] request_id={request_id}")
    print(f"[Callback] status={request.status}")
    print(f"[Callback] result type={type(request.result)}")
    if isinstance(request.result, dict):
        print(f"[Callback] result keys={list(request.result.keys())}")

    # 构造结果对象
    result_data = request.result
    if request.status == "error":
        result_data = {"status": "error", "error": request.error}
    elif isinstance(result_data, dict):
        if "status" not in result_data:
            result_data["status"] = "success"
    else:
        result_data = {"status": "success", "result": result_data}

    print(f"[Callback] final result_data keys={list(result_data.keys()) if isinstance(result_data, dict) else 'N/A'}")

    # ===== 消息落盘 =====
    _log_callback_to_file(request_id, {
        "status": request.status,
        "error": request.error,
        "result_keys": list(request.result.keys()) if isinstance(request.result, dict) else str(type(request.result)),
    }, result_data)

    # ===== 性能监测：记录 submit_result 前的时间 =====
    perf_before_submit = time.time()
    
    if manager.submit_result(request_id, result_data):
        # ===== 性能监测：记录回调处理完成时间 =====
        perf_callback_end = time.time()
        perf_callback_duration = perf_callback_end - perf_callback_start
        perf_submit_duration = perf_callback_end - perf_before_submit
        perf_end_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        print(f"[PERF_CALLBACK] ✅ 回调处理完成 [时间: {perf_end_time_str}] [总耗时: {perf_callback_duration*1000:.2f}ms] [submit耗时: {perf_submit_duration*1000:.2f}ms]")
        return {"status": "ok"}

    raise HTTPException(status_code=404, detail="Request ID not found or already processed")


@router.post("/workflow")
async def execute_workflow(raw_request: Request, request: WorkflowExecuteRequest):
    """
    执行工作流

    向 AI_Run 服务发送请求，转发消息给前端
    """
    # ===== 性能监测：记录 API 请求到达时间 =====
    perf_api_start = time.time()
    perf_api_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    logger.info(f"[PERF_API] 🚀 /workflow API 收到请求 [时间: {perf_api_time_str}]")
    print(f"[PERF_API] 🚀 /workflow API 收到请求 [时间: {perf_api_time_str}]")

    try:
        workflow_run_id = request.workflow_run_id or str(uuid.uuid4())  # 使用 UUID 而不是固定字符串
        user_id = request.user_id or "anonymous"

        # ===== User API Keys: verify JWT and fetch keys if "own" mode =====
        user_api_keys: Optional[dict] = None

        # Debug: log received api_key_source
        logger.info(f"[API Keys DEBUG] Received api_key_source: {request.api_key_source}")

        auth_header = raw_request.headers.get("authorization", "")
        logger.info(f"[API Keys DEBUG] Authorization header present: {bool(auth_header)}")

        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            logger.info(f"[API Keys DEBUG] Token extracted, length: {len(token)}")
            safe_user_id = verify_user_token(token)
            logger.info(f"[API Keys DEBUG] JWT verification result: {safe_user_id[:8] if safe_user_id else 'FAILED'}")

            if safe_user_id:
                user_id = safe_user_id  # trust JWT over body
                if (
                    request.api_key_source
                    and isinstance(request.api_key_source, dict)
                    and request.api_key_source.get("default") == "own"
                ):
                    logger.info(f"[API Keys DEBUG] Fetching user keys for {safe_user_id[:8]}...")
                    all_user_keys = fetch_user_api_keys(safe_user_id)
                    logger.info(f"[API Keys DEBUG] Fetched all user keys: {list(all_user_keys.keys()) if all_user_keys else 'NONE'}")

                    if all_user_keys:
                        # Filter to only providers the frontend enabled
                        requested_providers = request.api_key_source.get("providers")
                        logger.info(f"[API Keys DEBUG] Requested providers: {requested_providers}")

                        if requested_providers and isinstance(requested_providers, list):
                            allowed_keys = {p.upper() + "_API_KEY" for p in requested_providers}
                            logger.info(f"[API Keys DEBUG] Allowed keys: {allowed_keys}")
                            user_api_keys = {k: v for k, v in all_user_keys.items() if k in allowed_keys}
                            logger.info(f"[API Keys DEBUG] Filtered user keys: {list(user_api_keys.keys())}")
                        else:
                            user_api_keys = all_user_keys
                            logger.info(f"[API Keys DEBUG] No provider filter, using all keys")

                        logger.info(f"[API Keys] ✅ Using user keys for user {safe_user_id[:8]}...: {list(user_api_keys.keys())}")
                    else:
                        logger.warning(f"[API Keys] ⚠️ User {safe_user_id[:8]}... requested own keys but none found")
                else:
                    logger.info(f"[API Keys DEBUG] api_key_source check failed: exists={bool(request.api_key_source)}, is_dict={isinstance(request.api_key_source, dict)}, default={request.api_key_source.get('default') if request.api_key_source else 'N/A'}")
            else:
                logger.warning("[API Keys] ⚠️ Authorization header present but token invalid")
        else:
            logger.info("[API Keys DEBUG] No Authorization header or not Bearer format")
        # workflow_id: 如果为空则设为 None，不使用 "default_workflow" 字符串
        # 这样可以避免数据库 UUID 类型字段报错
        workflow_id = request.workflow_id if request.workflow_id else None
        
        # ===== 性能监测：记录解析参数完成时间 =====
        perf_params_parsed = time.time()
        logger.info(f"[PERF_API] ✅ 参数解析完成 [耗时: {perf_params_parsed - perf_api_start:.3f}s]")
        
        # 创建执行器和事件适配器
        perf_create_executor_start = time.time()
        executor = WorkflowExecutor()
        interaction_manager = WorkflowInteractionManager()
        adapter = create_adapter()
        
        # ===== 性能监测：记录执行器创建完成时间 =====
        perf_executor_created = time.time()
        logger.info(f"[PERF_API] ✅ 执行器创建完成 [耗时: {perf_executor_created - perf_create_executor_start:.3f}s] [总计: {perf_executor_created - perf_api_start:.3f}s]")
        print(f"[PERF_API] ✅ 执行器创建完成 [耗时: {perf_executor_created - perf_create_executor_start:.3f}s]")
        
        async def event_generator():
            try:
                # 发送项目信息
                project_info_event = {
                    "type": "project_info", 
                    "content": {
                        "workflow_run_id": workflow_run_id,
                        "chat_id": request.chat_id,
                        "project_id": request.project_id,
                        "workflow_id": workflow_id,
                        "user_id": user_id,
                        "project_dir": f"/tmp/test_workflow/{workflow_run_id}",
                    }
                }
                yield json.dumps(project_info_event) + "\n"
                
                # ===== 性能监测：记录进入 executor.execute() 前的时间 =====
                perf_before_execute = time.time()
                perf_before_exec_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                logger.info(f"[PERF_API] 🔹 准备进入 executor.execute() [时间: {perf_before_exec_time_str}] [距API请求: {perf_before_execute - perf_api_start:.3f}s]")
                print(f"[PERF_API] 🔹 准备进入 executor.execute() [时间: {perf_before_exec_time_str}] [距API请求: {perf_before_execute - perf_api_start:.3f}s]")
                
                # 执行工作流并转换事件
                # 将 attached_files 转换为字典列表（如果存在）
                attached_files_data = None
                if request.attached_files:
                    attached_files_data = [f.model_dump() for f in request.attached_files]
                attached_images_data = None
                if request.attached_images:
                    attached_images_data = [img.model_dump() for img in request.attached_images]
                
                async for event in executor.execute(
                    workflow_id,
                    request.message,
                    use_ai_run_cua=request.use_ai_run_cua,
                    ai_run_url=request.ai_run_url,
                    workflow_run_id=workflow_run_id,
                    user_id=user_id,
                    interaction_manager=interaction_manager,
                    chat_id=request.chat_id,
                    project_id=request.project_id,
                    attached_files=attached_files_data,
                    attached_images=attached_images_data,
                    user_api_keys=user_api_keys,
                ):
                    # 转换事件格式
                    adapted_events = adapter.adapt(event)
                    
                    # 调试日志：打印 client_request 事件
                    if event.get("type") == "client_request":
                        print(f"[Workflow API] 🔔 收到 client_request 事件: {event}")
                        print(f"[Workflow API] 🔔 adapted_events: {adapted_events}")
                    
                    for adapted_event in adapted_events:
                        # 调试日志：打印发送给前端的 client_request 事件
                        if adapted_event.get("type") == "client_request":
                            print(f"[Workflow API] 📤 发送 client_request 给前端: {adapted_event}")
                        yield json.dumps(adapted_event) + "\n"
                
                # 结束时清理
                for final_event in adapter.finalize():
                    yield json.dumps(final_event) + "\n"
                
            except Exception as e:
                error_msg = f"Workflow Error: {str(e)}"
                print(error_msg)
                traceback.print_exc()
                yield json.dumps({
                    "type": "error",
                    "message": error_msg
                }) + "\n"
        
        return StreamingResponse(event_generator(), media_type="application/x-ndjson")
    
    except Exception as e:
        print("!!! CRITICAL ERROR IN WORKFLOW ENDPOINT !!!")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
