"""
AI_Run LangChain 异步流式服务器 (FastAPI)

支持:
- LangChain Planner 流式输出
- LangChain Actor 流式输出
- 新CUA事件格式 (cua_start/delta/update/end)
- 角色区分 (planner/actor)
- 完整的 Token 追踪
- 统一的流式事件格式
- 配置驱动的版本切换
"""

import os
import json
import asyncio
import gc
import shutil
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# 旧架构已移除：useit_loop_async_langchain
# from useit_ai_run.loop.useit_loop_async_langchain import useit_loop_async_langchain

# V2 架构：直接使用 FlowProcessor.step() 方法（无需额外导入）

from useit_ai_run.utils import LoggerUtils, save_base64_image, get_api_keys

# 事件系统（已简化，暂时保留 import 以便回滚）
# from useit_ai_run.events import StreamEventManager

# CUA Request 管理
from useit_ai_run.request_manager import request_manager

# S3 文件下载
from useit_ai_run.utils.s3_downloader import get_s3_downloader

from useit_ai_run.app_utils import (
    setup_directories,
    setup_logging_directory,
    get_or_create_flow_processor,
    create_run_logger,
)
from useit_ai_run.utils.run_logger import StreamMessagePersister

# State Store for elastic scaling
from useit_ai_run.runtime.state_store import StateStoreFactory

# Request-level token tracking
from useit_ai_run.llm_utils.request_token_tracker import (
    get_or_create as get_or_create_tracker,
    set_current as set_current_tracker,
    reset_current as reset_current_tracker,
    remove as remove_tracker,
)

# gui_v2 架构：GUIAgent 在 flow_processor.step() 中按需创建
# from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2 import GUIAgent

UTC_PLUS_8 = timezone(timedelta(hours=8))

# 使用环境变量配置，支持生产环境部署
RUN_LOG_DIR = os.getenv("RUN_LOG_DIR", "logs/useit_ai_run_logs")

api_keys = get_api_keys()

# Setup
setup_directories()
app_logger = LoggerUtils(component_name="app_async_langchain")

# 应用生命周期管理
@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用生命周期管理"""
    # 启动
    app_logger.logger.info("AI_Run LangChain Async Streaming API starting up...")
    
    # 初始化 StateStore
    state_store = StateStoreFactory.get_store()
    store_stats = state_store.get_stats()
    app_logger.logger.info(f"StateStore initialized: type={store_stats.get('type')}, stats={store_stats}")
    
    yield
    
    # 关闭
    app_logger.logger.info("AI_Run LangChain Async Streaming API shutting down...")
    
    # 关闭 StateStore
    StateStoreFactory.close_store()
    app_logger.logger.info("StateStore closed")
    
    # 强制垃圾回收以清理未关闭的连接
    collected = gc.collect()
    app_logger.logger.info(f"Garbage collection completed, collected {collected} objects")

# FastAPI app
app = FastAPI(
    title="AI_Run LangChain Async Streaming API",
    description="基于 LangChain 的异步流式 Computer Use Agent - 支持新CUA事件格式",
    version="3.1.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state (内存缓存，用于快速访问)
# 注意：这些只是本地缓存，真正的持久化状态存储在 StateStore 中
# 在弹性扩展场景下，FlowProcessor 会从 StateStore 恢复状态
task_id_to_flow_processor: Dict = {}
task_session_progress: Dict[str, Dict[str, Any]] = {}

# CUA Request Manager (全局单例) - 从 request_manager 模块导入

# 旧组件已移除，现在使用 gui_v2 的 GUIAgent
# GUIAgent 在 flow_processor.step() 中按需创建
app_logger.logger.info("GUI V2 architecture initialized - GUIAgent created on demand")


@app.get("/")
async def root():
    """健康检查"""
    return {
        "status": "ok",
        "message": "AI_Run V2 Async Streaming API",
        "version": "4.0.0",
        "features": ["gui_v2", "cua_events", "streaming"],
        "event_format": "new_cua_format",
        "supported_events": ["cua_start", "cua_delta", "cua_update", "cua_end"],
    }


@app.get("/health")
async def health_check():
    """标准健康检查端点"""
    return {
        "status": "healthy",
        "service": "AI_Run LangChain Async Streaming API",
        "version": "3.1.0",
        "timestamp": datetime.now(UTC_PLUS_8).isoformat()
    }


@app.get("/config")
async def get_config():
    """获取当前配置信息"""
    state_store = StateStoreFactory.get_store()
    return {
        "architecture": "gui_v2",
        "actor_model": os.getenv("ACTOR_MODEL", "gemini-3-flash-preview"),
        "planner_model": os.getenv("PLANNER_MODEL", "gpt-5.2"),
        "environment_variables": {
            "ACTOR_MODEL": os.getenv("ACTOR_MODEL"),
            "PLANNER_MODEL": os.getenv("PLANNER_MODEL"),
        },
        "state_store": state_store.get_stats(),
    }


@app.get("/state-store/stats")
async def get_state_store_stats():
    """获取状态存储统计信息"""
    state_store = StateStoreFactory.get_store()
    return {
        "status": "ok",
        "stats": state_store.get_stats(),
        "active_tasks": state_store.list_active_tasks(),
    }


@app.get("/state-store/task/{task_id}")
async def get_task_state(task_id: str):
    """获取指定任务的状态（调试用）"""
    state_store = StateStoreFactory.get_store()
    
    runtime_state = state_store.load_runtime_state(task_id)
    session_progress = state_store.load_session_progress(task_id)
    
    if not runtime_state and not session_progress:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    
    return {
        "task_id": task_id,
        "has_runtime_state": runtime_state is not None,
        "has_session_progress": session_progress is not None,
        "is_alive": state_store.is_task_alive(task_id),
        "runtime_state": runtime_state,
        "session_progress": session_progress,
    }


@app.delete("/state-store/task/{task_id}")
async def delete_task_state(task_id: str):
    """删除指定任务的状态（调试用）"""
    state_store = StateStoreFactory.get_store()
    
    # 同时从内存缓存中删除
    task_id_to_flow_processor.pop(task_id, None)
    task_session_progress.pop(task_id, None)
    remove_tracker(task_id)

    deleted = state_store.delete_task_state(task_id)
    
    return {
        "status": "ok" if deleted else "not_found",
        "task_id": task_id,
        "deleted": deleted,
    }


@app.post("/generate_action_stream_langchain")
async def generate_action_stream_langchain(request: Request):
    """
    LangChain 流式生成 action (Server-Sent Events)
    
    支持 LangChain Planner 和 Actor 的完整流式输出

    Request body:
    {
        "user_id": "string",
        "task_id": "string", 
        "workflow_id": "string",
        "query": "string",
        "screenshot": "base64_encoded_image",
        "uia_data": {},
        "actor_model": "gemini-3-flash-preview",  # optional
        "planner_model": "gpt-4o-mini",  # optional
        "use_langchain_planners": true,  # optional, default: true
        "planner_streaming": true  # optional, default: true
    }

    Response: Server-Sent Events (SSE) - 新CUA格式
    - data: {"type": "status", "content": "..."}
    - data: {"type": "cua_start", "cuaId": "...", "step": 1, "title": "..."}  # 开始CUA步骤
    - data: {"type": "cua_delta", "cuaId": "...", "reasoning": "...", "role": "planner|actor"}  # 思考过程增量
    - data: {"type": "cua_update", "cuaId": "...", "content": {...}, "role": "actor"}  # Actor动作更新
    - data: {"type": "cua_end", "cuaId": "...", "status": "...", "action": {...}}  # CUA步骤完成
    - data: {"type": "planner_complete", "content": {...}}  # Planner 完成
    - data: {"type": "metadata", "content": {...}}
    - data: {"type": "final_result", "content": {...}}
    """
    try:
        from useit_ai_run.node_handler.base_v2 import SCREENSHOT_NOT_REQUIRED_TYPES
        
        data = await request.json()

        # 验证必需字段（screenshot 改为可选，根据节点类型动态判断）
        required_fields = ['task_id', 'workflow_id', 'query']
        for field in required_fields:
            if field not in data:
                raise HTTPException(status_code=400, detail=f'Missing required field: {field}')

        # Note: Graph processing is now handled by GraphManager from Supabase
        # No need to process local graph.json files

        # 提取 S3 上传相关参数
        project_id = data.get("project_id")
        chat_id = data.get("chat_id")
        enable_s3_upload = bool(project_id and chat_id)
        
        # ===== 下载 attached_files 从 S3 =====
        attached_files = data.get("attached_files", [])
        if attached_files and project_id:
            try:
                s3_downloader = get_s3_downloader()
                # 下载文件并添加 local_path 字段
                updated_attached_files = await s3_downloader.download_attached_files(
                    attached_files=attached_files,
                    project_id=project_id,
                )
                # 更新 data 中的 attached_files
                data["attached_files"] = updated_attached_files
                app_logger.logger.info(
                    f"Downloaded {len([f for f in updated_attached_files if f.get('local_path')])} "
                    f"attached files for project {project_id}"
                )
            except Exception as e:
                app_logger.logger.warning(f"Failed to download attached files: {e}")
                # 不阻塞请求，继续处理
        
        # 设置日志目录 (使用新的 RunLogger，支持 S3 上传)
        run_logger = create_run_logger(
            task_id=data["task_id"],
            workflow_id=data["workflow_id"],
            run_log_dir=RUN_LOG_DIR,
            endpoint_prefix="gen-act-stream-langchain",
            project_id=project_id,
            chat_id=chat_id,
            enable_s3_upload=enable_s3_upload,
        )
        
        # 创建流式消息落盘器
        stream_persister = StreamMessagePersister(run_logger)
        
        # workflow 目录（用于保存 workflow 级别的文件）
        task_parent_folder = run_logger.workflow_dir

        # 提取截图 base64（可选，稍后保存到 step 目录）
        screenshot_base64 = data.pop("screenshot", None)
        
        # 提取执行结果（用于 Word/Excel 等需要回调的节点）
        execution_result = data.pop("execution_result", None)
        if execution_result:
            print(f"[USEIT DEBUG] 收到执行结果: keys={list(execution_result.keys()) if isinstance(execution_result, dict) else 'N/A'}")

        # 保存原始请求数据的副本（用于后续落盘，因为 data 可能被修改）
        original_request_data = data.copy()

        # 获取或创建 flow processor
        flow_processor = get_or_create_flow_processor(
            task_id_to_flow_processor=task_id_to_flow_processor,
            task_id=data["task_id"],
            workflow_id=data["workflow_id"],
        )
        
        # 获取当前活动节点信息，用于创建 node 和 step 目录
        node_id, node_dict, _ = flow_processor.get_active_node_details()
        if not node_id:
            # 尝试启动流程
            node_id, node_dict = flow_processor.start_procedure()
        
        if node_id and node_dict:
            node_type = node_dict.get("data", {}).get("type", node_dict.get("type", "unknown"))
            node_name = node_dict.get("data", {}).get("name", node_dict.get("data", {}).get("title", ""))
            
            # 检查当前节点是否需要截图
            requires_screenshot = node_type not in SCREENSHOT_NOT_REQUIRED_TYPES
            if requires_screenshot and not screenshot_base64:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Node type '{node_type}' requires screenshot but none provided"
                )
            
            # 创建 node 目录
            run_logger.start_node(node_id, node_type=node_type, node_name=node_name)
            
            # 创建 step 目录
            step_dir = run_logger.start_step()
            
            # 使用 step 目录作为 log_folder
            log_folder = step_dir
        else:
            # 如果没有节点，使用 workflow 目录
            log_folder = run_logger.workflow_dir
        
        # 保存截图到 step 目录（如果有截图的话）
        screenshot_path = save_base64_image(screenshot_base64, log_folder) if screenshot_base64 else ""
        
        # 设置截图路径到 run_logger（用于 S3 上传）
        if screenshot_path:
            run_logger.set_screenshot_path(screenshot_path)
        
        # 从 uia_data 提取屏幕分辨率并设置到 models 缓存
        # 这样 unified_planner / actor 调用 get_screen_resolution() 时能拿到 local engine 的真实值
        _uia = data.get("uia_data") or {}
        _sw = _uia.get("screen_width")
        _sh = _uia.get("screen_height")
        if _sw and _sh:
            _sw, _sh = int(_sw), int(_sh)
            try:
                from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import set_screen_resolution
                set_screen_resolution(_sw, _sh)
                app_logger.logger.info(f"[Resolution] Screen resolution set from uia_data: {_sw}x{_sh}")
            except Exception as _e:
                app_logger.logger.warning(f"[Resolution] Failed to set screen resolution: {_e}")
        else:
            app_logger.logger.warning(
                f"[Resolution] uia_data missing screen_width/screen_height: "
                f"screen_width={_sw}, screen_height={_sh}"
            )

        # DEBUG: 打印截图信息和保存路径
        print(f"\n{'='*60}")
        print(f"[USEIT DEBUG] 收到预测请求")
        print(f"[USEIT DEBUG] task_id: {data.get('task_id')}")
        print(f"[USEIT DEBUG] query: {data.get('query')}")
        print(f"[USEIT DEBUG] uia_data: screen={_sw}x{_sh}")
        print(f"[USEIT DEBUG] screenshot_base64 长度: {len(screenshot_base64) if screenshot_base64 else 0}")
        print(f"[USEIT DEBUG] screenshot 保存路径: {screenshot_path}")
        print(f"[USEIT DEBUG] execution_result: {'有' if execution_result else '无'}")
        if execution_result:
            print(f"[USEIT DEBUG] execution_result.execution.success: {execution_result.get('execution', {}).get('success')}")
            print(f"[USEIT DEBUG] execution_result.snapshot: {'有' if execution_result.get('snapshot') else '无'}")
        print(f"{'='*60}\n")
        
        # ===== 落盘完整请求（包含 screenshot 元信息和 execution_result）=====
        run_logger.log_incoming_request(
            request_data=original_request_data,
            screenshot_base64=screenshot_base64,
            execution_result=execution_result,
        )
        # 注意：api_request.json 已移除，使用 incoming_request.json 替代（包含更完整的元信息）

        # 生成 milestone history（使用 AIMarkdownTransformer，替代旧的 history_md_generator）
        try:
            from useit_ai_run.runtime.transformers.ai_markdown_transformer import AIMarkdownTransformer
            transformer = AIMarkdownTransformer(
                state=flow_processor.runtime_state.state,
                include_variables=True,
                include_history=False,
                graph_nodes=flow_processor.graph_manager.nodes,
                graph_edges=flow_processor.graph_manager.edges,
            )
            milestone_history_md = transformer.transform()
        except Exception as e:
            app_logger.logger.warning(f"生成 milestone history 失败: {e}")
            milestone_history_md = f"# Task Progress\n(Generation failed: {e})"

        app_logger.log_text(milestone_history_md, "milestone_history.md", log_folder)

        # 流式生成函数
        async def event_stream():
            """生成 SSE 事件流"""
            # 标记是否已经正确结束 step（用于 finally 中的清理）
            step_ended = False
            node_ended = False
            last_cua_end_event = None  # 保存最后一个 cua_end 事件用于 finally 中构建 runtime_memory

            # 绑定 request-level token tracker（跨 step 累加）
            _tracker = get_or_create_tracker(data["task_id"])
            _tracker_token = set_current_tracker(_tracker)

            try:
                # 构建 action_history
                task_session_progress_for_history = task_session_progress.get(data["task_id"], {})
                action_history = task_session_progress_for_history.get("current_action_history", {})
                
                # 注意：不再发送冗余的 status 消息，CUA 事件已提供足够的状态信息
                
                # 发送配置信息
                config_info = {
                    "type": "config_info",
                    "content": {
                        "architecture": "gui_v2",
                        "planner_model": data.get("planner_model", "gpt-5.2"),
                        "actor_model": data.get("actor_model", "gemini-3-flash-preview"),
                    }
                }
                yield f"data: {json.dumps(config_info, ensure_ascii=False)}\n\n"
                
                # 收集所有事件用于构建 loop_result
                events = []
                final_loop_result = None
                planner_events = []
                actor_events = []

                # ===== 事件系统已简化，不再使用 StreamEventManager =====
                # stream_manager = StreamEventManager(trace_id=data["task_id"])

                # V2 架构：直接使用 flow_processor.step()
                app_logger.logger.info("[V2] Using flow_processor.step()")

                # Merge user API keys if provided
                effective_api_keys = api_keys.copy()
                user_api_keys = data.get("user_api_keys")
                if user_api_keys and isinstance(user_api_keys, dict):
                    # Log which keys will be replaced
                    replaced_keys = [k for k in user_api_keys.keys() if k in api_keys]
                    new_keys = [k for k in user_api_keys.keys() if k not in api_keys]

                    app_logger.logger.info(f"[API Keys] 🔑 User API Keys detected:")
                    for key_name, key_value in user_api_keys.items():
                        masked = f"{key_value[:7]}...{key_value[-4:]}" if len(key_value) > 11 else "***"
                        source = "USER (replacing server key)" if key_name in api_keys else "USER (new)"
                        app_logger.logger.info(f"  • {key_name}: {masked} ({source})")

                    effective_api_keys.update(user_api_keys)

                    if replaced_keys:
                        app_logger.logger.info(f"[API Keys] ✅ Replaced server keys: {replaced_keys}")
                    if new_keys:
                        app_logger.logger.info(f"[API Keys] ➕ Added new keys: {new_keys}")
                else:
                    app_logger.logger.info(f"[API Keys] 🔧 Using server keys only: {list(api_keys.keys())}")

                # 标记本次 step 的 user key 来源（用于区分 official/user）
                _tracker.begin_step(user_api_keys=user_api_keys)

                raw_event_stream = flow_processor.step(
                    screenshot_path=screenshot_path,
                    uia_data=data.get("uia_data", {}),
                    action_history=action_history,
                    query=data["query"],
                    history_md=milestone_history_md,
                    log_folder=log_folder,
                    planner_model=data.get("planner_model", "gpt-5.2"),
                    planner_api_keys=effective_api_keys,
                    actor_model=data.get("actor_model", "gemini-3-flash-preview"),
                    execution_result=execution_result,  # 传递执行结果
                    project_id=project_id,
                    chat_id=chat_id,
                    attached_files=data.get("attached_files"),  # 传递附件文件
                    additional_context=data.get("additional_context"),  # 项目目录结构
                    run_logger=run_logger,  # 传递 RunLogger 用于日志落盘和 S3 上传
                )

                # ===== 直接处理原始事件流（绕过 adapter/manager）=====
                # 原来的傻逼设计：raw_event_stream -> adapter 转换 -> manager 包装 -> yield
                # 现在：raw_event_stream -> 直接 yield
                # standard_event_stream = stream_manager.stream_events(raw_event_stream)

                # 直接处理原始事件流
                async for event in raw_event_stream:
                    # event 已经是 dict，不需要转换
                    event_dict = event if isinstance(event, dict) else event.dict()

                    # ===== 流式消息落盘 =====
                    # 将每个事件追加到 stream_messages.jsonl 文件
                    stream_persister.persist(event_dict, level="all")

                    # 收集事件
                    events.append(event_dict)

                    # 分类收集事件（新CUA格式）
                    event_type = event_dict.get("type", "")
                    # 兼容 'role' 和 'kind' 字段
                    event_role = event_dict.get("kind") or event_dict.get("role", "")

                    # 根据事件类型和角色分类
                    if event_type in ["cua_delta", "cua_update"] and event_role == "planner":
                        planner_events.append(event_dict)
                    elif event_type in ["cua_delta", "cua_update"] and event_role == "actor":
                        actor_events.append(event_dict)
                    elif event_type.startswith("planner_") or event_type == "planner_complete":
                        planner_events.append(event_dict)
                    elif event_type.startswith("actor_") or event_type == "actor_complete":
                        actor_events.append(event_dict)
                    elif event_type in ["cua_start", "cua_end"]:
                        # CUA生命周期事件，计入整体统计
                        pass
                    
                    # 实时流式传输事件（发送标准格式）- 先 yield，再处理日志
                    sse_data = f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"

                    # DEBUG: 打印流式输出事件
                    # 注意：现在直接透传，不再经过 adapter 转换
                    if event_type in ["tool_call", "action", "cua_action", "cua_update", "node_complete", "cua_end"]:
                        print(f"[USEIT STREAM] type={event_type}, event={json.dumps(event_dict, ensure_ascii=False)[:500]}")
                    elif event_type == "cua_delta":
                        # cua_delta 太多，只打印摘要
                        reasoning = event_dict.get("reasoning", "")[:50] if event_dict.get("reasoning") else ""
                        # print(f"[USEIT STREAM] type=cua_delta, role={event_role}, reasoning={reasoning}...")

                    # 对于 workflow_complete 事件，先发送 token usage
                    # （因为 Backend executor 收到 workflow_complete 后会 return，不再读后续事件）
                    if event_type == "workflow_complete" and _tracker:
                        token_usage_event = {
                            "type": "internal.step_token_usage",
                            "content": _tracker.get_summary(),
                        }
                        yield f"data: {json.dumps(token_usage_event, ensure_ascii=False)}\n\n"
                        print(f"[DEBUG] Yielded SSE event: type=internal.step_token_usage (before workflow_complete)")

                    # 先 yield 事件给前端，再处理日志和 S3 上传
                    yield sse_data
                    print(f"[DEBUG] Yielded SSE event: type={event_type}")
                    
                    # ===== 根据事件类型更新 node/step 目录 =====
                    # 注意：node 和 step 目录已在请求开始时创建，这里只处理结束事件
                    # 重要：这些操作在 yield 之后执行，不会阻塞前端
                    if event_type == "cua_end":
                        print(f"[DEBUG] Processing cua_end event, starting end_step...")
                        last_cua_end_event = event_dict  # 保存用于 finally
                        
                        # 结束当前 step，记录 action 摘要
                        action_info = event_dict.get("action", {})
                        action_summary = ""
                        action_str = ""
                        if action_info:
                            action_type = action_info.get("action", "") or action_info.get("type", "")
                            if action_type == "click":
                                coord = action_info.get('coordinate', [])
                                action_summary = f"Click ({coord})"
                                action_str = f"click @ ({coord[0]}, {coord[1]})" if len(coord) >= 2 else f"click @ {coord}"
                            elif action_type == "type":
                                text = action_info.get('text', '')
                                action_summary = f"Type: {text[:30]}"
                                action_str = f"type '{text[:50]}'"
                            elif action_type == "scroll":
                                coord = action_info.get('coordinate', [])
                                direction = action_info.get('direction', '')
                                action_summary = f"Scroll ({coord}, {direction})"
                                action_str = f"scroll {direction} @ ({coord})"
                            elif action_type == "execute_code":
                                action_summary = event_dict.get("title", "Execute code")
                                action_str = action_summary
                            else:
                                action_summary = action_type or event_dict.get("title", "")
                                action_str = action_type or event_dict.get("title", "")
                        
                        # 构建 runtime_memory 用于 S3 上传
                        runtime_memory = {
                            "Observation": event_dict.get("observation", "屏幕截图已获取"),
                            "Reasoning": event_dict.get("reasoning", ""),
                            "Action": action_str or action_summary,
                            "is_node_completed": event_dict.get("is_node_completed", False),
                            "current_state": {
                                "iteration": run_logger.global_step_number,
                                "action": action_info,
                            },
                            "node_completion_summary": action_summary or event_dict.get("title", ""),
                            "status": event_dict.get("status", "success"),
                            "error_message": event_dict.get("error_message"),
                            "processed_node_id": run_logger.current_node_id,
                            "processed_node_type": run_logger._current_node_type,
                        }
                        
                        print(f"[DEBUG] Calling run_logger.end_step with S3 upload...")
                        run_logger.end_step(
                            status=event_dict.get("status", "completed"),
                            action_summary=action_summary or event_dict.get("title", ""),
                            runtime_memory=runtime_memory,
                            screenshot_path=screenshot_path,
                        )
                        step_ended = True
                        print(f"[DEBUG] end_step completed")
                    elif event_type in ["node_end", "node_complete"]:
                        # 结束当前 node
                        run_logger.end_node(
                            status=event_dict.get("status", "completed"),
                        )
                        node_ended = True

                    # 检查是否完成单个步骤
                    # 注意：现在直接透传，event 是 dict 不是 Pydantic model
                    event_type = event_dict.get("type", "")
                    if event_type in ["node_complete", "workflow_complete"]:
                        if event_type == "node_complete":
                            # 直接从 event_dict 获取数据（不再是 Pydantic model）
                            metadata = event_dict.get("content", {})
                            if isinstance(metadata, dict):
                                # metadata 中包含原始的 content 数据
                                vlm_plan = metadata.get("vlm_plan", {})
                                is_node_completed = vlm_plan.get("is_node_completed", metadata.get("is_node_completed", False))
                                
                                # 判断工作流是否完成：优先从 metadata 读取（End 节点会设置），否则根据 next_node_id 判断
                                next_node_id = metadata.get("next_node_id")
                                is_workflow_completed = metadata.get("is_workflow_completed", False) or vlm_plan.get("is_workflow_completed", False)

                                # 构建 loop_result（用于更新进度）
                                loop_result = {
                                    "action": metadata.get("action"),
                                    "processed_node_id": event_dict.get("node_id") or metadata.get("node_id"),
                                    "processed_node_type": event_dict.get("node_type") or metadata.get("node_type"),
                                    "node_type": event_dict.get("node_type") or metadata.get("node_type"),
                                    "is_node_completed": is_node_completed,
                                    "is_workflow_completed": is_workflow_completed,
                                    "next_node_id_to_process": next_node_id,
                                    "action_summary": metadata.get("action_summary", ""),
                                    "node_completion_summary": metadata.get("node_completion_summary", "") if is_node_completed else "",
                                    "token_usage": _tracker.get_summary() if _tracker else {},
                                    "timing_usage": {},
                                    "workflow_id": flow_processor.workflow_id
                                }

                                # 使用 RuntimeStateManager 更新进度
                                # 生成 milestone_md 使用 AIMarkdownTransformer
                                from useit_ai_run.runtime.transformers import AIMarkdownTransformer
                                milestone_md = AIMarkdownTransformer(
                                    flow_processor.runtime_state.state,
                                    graph_nodes=flow_processor.graph_manager.nodes,
                                    graph_edges=flow_processor.graph_manager.edges,
                                ).transform()
                                
                                # 构建 session_progress（从 RuntimeStateManager 获取）
                                session_progress = {
                                    "completed_nodes": {
                                        node.node_def_id: {
                                            "node_type": node.original_node_type,
                                            "summary": node.history_summary or "",
                                            "status": node.status.value,
                                        }
                                        for node in flow_processor.runtime_state.get_completed_nodes()
                                    },
                                    "is_task_complete": is_workflow_completed,
                                    "current_processing_node_id": next_node_id,
                                    "workflow_id": data["workflow_id"],
                                    "task_id": data["task_id"],
                                }
                                task_session_progress[data["task_id"]] = session_progress
                                
                                # ===== 保存状态到 StateStore (支持弹性扩展) =====
                                try:
                                    from useit_ai_run.app_utils import save_flow_processor_state
                                    save_flow_processor_state(
                                        task_id=data["task_id"],
                                        flow_processor=flow_processor,
                                        session_progress=session_progress,
                                    )
                                except Exception as state_save_error:
                                    app_logger.logger.warning(f"Failed to save state to StateStore: {state_save_error}")

                                # 只在节点真正完成时才退出循环
                                if is_node_completed:
                                    final_loop_result = loop_result
                                    final_loop_result["milestone_md"] = milestone_md
                                    final_loop_result["langchain_events"] = {
                                        "planner_events_count": len(planner_events),
                                        "actor_events_count": len(actor_events),
                                        "total_events_count": len(events)
                                    }
                                    
                                    # 如果工作流完成，先发送 token usage，再发送 workflow_complete
                                    # （因为 Backend executor 收到 workflow_complete 后会 return，不再读后续事件）
                                    if is_workflow_completed:
                                        # 先发 token usage
                                        if _tracker:
                                            token_usage_event = {
                                                "type": "internal.step_token_usage",
                                                "content": _tracker.get_summary(),
                                            }
                                            yield f"data: {json.dumps(token_usage_event, ensure_ascii=False)}\n\n"
                                            print(f"[DEBUG] Yielded SSE event: type=internal.step_token_usage (before workflow_complete)")

                                        workflow_complete_event = {
                                            "type": "workflow_complete",
                                            "content": {
                                                "is_workflow_completed": True,
                                                "message": "Workflow completed successfully"
                                            }
                                        }
                                        yield f"data: {json.dumps(workflow_complete_event, ensure_ascii=False)}\n\n"
                                        print(f"[DEBUG] Yielded SSE event: type=workflow_complete")

                                    break
                        elif event_type == "workflow_complete":
                            # 工作流完成事件 - 确保设置 is_workflow_completed
                            if final_loop_result:
                                final_loop_result["is_workflow_completed"] = True
                            break
    

                # 如果有最终结果，发送给前端
                if final_loop_result:
                    # session_progress 已经在上面更新过了，从 task_session_progress 中获取
                    session_progress = task_session_progress.get(data["task_id"], {})
                    session_progress["workflow_id"] = data["workflow_id"]
                    session_progress["task_id"] = data["task_id"]

                    # 发送最终结果
                    final_result = {
                        "type": "final_result",
                        "content": {
                            "loop_result": final_loop_result,
                            "session_progress": session_progress,
                            "milestone_md": final_loop_result.get("milestone_md", ""),
                            "langchain_summary": final_loop_result.get("langchain_events", {}),
                            "step_token_usage": _tracker.get_summary() if _tracker else {},
                        }
                    }
                    yield f"data: {json.dumps(final_result, ensure_ascii=False)}\n\n"

                # 始终发送 token usage（不依赖 final_loop_result）
                if _tracker:
                    token_usage_event = {
                        "type": "internal.step_token_usage",
                        "content": _tracker.get_summary(),
                    }
                    yield f"data: {json.dumps(token_usage_event, ensure_ascii=False)}\n\n"
                    print(f"[DEBUG] Yielded SSE event: type=internal.step_token_usage")

                # 发送完成信号
                yield f"data: {json.dumps({'type': 'done'})}\n\n"

            except Exception as e:
                app_logger.logger.error(f"Error in LangChain event stream: {e}")
                import traceback
                traceback.print_exc()

                error_event = {
                    "type": "error",
                    "content": str(e),
                    "traceback": traceback.format_exc()
                }
                yield f"data: {json.dumps(error_event)}\n\n"
            
            finally:
                # 重置 ContextVar（tracker 本身保留在 dict 中，跨 step 累加）
                reset_current_tracker(_tracker_token)

                # ===== 确保 step 和 node 正确结束（即使出错或中断）=====
                try:
                    if not step_ended and run_logger.current_step_dir:
                        print(f"[DEBUG] Step not ended properly, calling end_step in finally...")
                        # 构建基本的 runtime_memory
                        runtime_memory = {
                            "Observation": "Step ended unexpectedly",
                            "Reasoning": "",
                            "Action": "",
                            "is_node_completed": False,
                            "current_state": {
                                "iteration": run_logger.global_step_number,
                                "action": last_cua_end_event.get("action", {}) if last_cua_end_event else {},
                            },
                            "node_completion_summary": "Step ended unexpectedly",
                            "status": "incomplete",
                            "error_message": "Step did not complete normally",
                            "processed_node_id": run_logger.current_node_id,
                            "processed_node_type": run_logger._current_node_type,
                        }
                        run_logger.end_step(
                            status="incomplete",
                            action_summary="Step ended unexpectedly",
                            runtime_memory=runtime_memory,
                            screenshot_path=screenshot_path,
                        )
                        print(f"[DEBUG] end_step called in finally")
                    
                    if not node_ended and run_logger.current_node_dir:
                        print(f"[DEBUG] Node not ended properly, calling end_node in finally...")
                        run_logger.end_node(status="incomplete")
                        print(f"[DEBUG] end_node called in finally")
                except Exception as cleanup_error:
                    app_logger.logger.warning(f"Error during cleanup in finally: {cleanup_error}")

        # 返回流式响应
        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        app_logger.logger.error(f"Error in generate_action_stream_langchain: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate_action_stream")
async def generate_action_stream(request: Request):
    """
    流式生成 action (向后兼容)
    直接转发到 V2 端点
    """
    return await generate_action_stream_langchain(request)


@app.post("/generate_action_langchain")
async def generate_action_langchain(request: Request):
    """
    LangChain 非流式生成 action
    
    收集所有流式事件并返回最终结果，支持 LangChain Planner 和 Actor
    """
    try:
        from useit_ai_run.node_handler.base_v2 import SCREENSHOT_NOT_REQUIRED_TYPES
        
        data = await request.json()

        # 验证（screenshot 改为可选，根据节点类型动态判断）
        required_fields = ['task_id', 'workflow_id', 'query']
        for field in required_fields:
            if field not in data:
                raise HTTPException(status_code=400, detail=f'Missing required field: {field}')

        # Note: Graph processing is now handled by GraphManager from Supabase
        # No need to process local graph.json files

        # 提取 project_id 用于 S3 下载
        project_id = data.get("project_id")
        
        # ===== 下载 attached_files 从 S3 =====
        attached_files = data.get("attached_files", [])
        if attached_files and project_id:
            try:
                s3_downloader = get_s3_downloader()
                updated_attached_files = await s3_downloader.download_attached_files(
                    attached_files=attached_files,
                    project_id=project_id,
                )
                data["attached_files"] = updated_attached_files
                app_logger.logger.info(
                    f"Downloaded {len([f for f in updated_attached_files if f.get('local_path')])} "
                    f"attached files for project {project_id}"
                )
            except Exception as e:
                app_logger.logger.warning(f"Failed to download attached files: {e}")

        # 从 uia_data 提取屏幕分辨率并设置到 models 缓存（非流式端点）
        _uia_ns = data.get("uia_data") or {}
        _sw_ns = _uia_ns.get("screen_width")
        _sh_ns = _uia_ns.get("screen_height")
        if _sw_ns and _sh_ns:
            _sw_ns, _sh_ns = int(_sw_ns), int(_sh_ns)
            try:
                from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v3.models import set_screen_resolution
                set_screen_resolution(_sw_ns, _sh_ns)
                app_logger.logger.info(f"[Resolution] Screen resolution set from uia_data: {_sw_ns}x{_sh_ns}")
            except Exception as _e:
                app_logger.logger.warning(f"[Resolution] Failed to set screen resolution: {_e}")

        log_folder, task_parent_folder, _ = setup_logging_directory(
            data["task_id"],
            run_log_dir=RUN_LOG_DIR,
            endpoint_prefix="gen-act-langchain"
        )

        screenshot_base64 = data.pop("screenshot", None)

        # 获取 flow processor
        flow_processor = get_or_create_flow_processor(
            task_id_to_flow_processor=task_id_to_flow_processor,
            task_id=data["task_id"],
            workflow_id=data["workflow_id"],
        )
        
        # 获取当前节点类型，检查是否需要截图
        node_id, node_dict, _ = flow_processor.get_active_node_details()
        if not node_id:
            node_id, node_dict = flow_processor.start_procedure()
        
        if node_id and node_dict:
            node_type = node_dict.get("data", {}).get("type", node_dict.get("type", "unknown"))
            requires_screenshot = node_type not in SCREENSHOT_NOT_REQUIRED_TYPES
            if requires_screenshot and not screenshot_base64:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Node type '{node_type}' requires screenshot but none provided"
                )
        
        screenshot_path = save_base64_image(screenshot_base64, log_folder) if screenshot_base64 else ""

        # 生成 history（使用 AIMarkdownTransformer）
        try:
            from useit_ai_run.runtime.transformers.ai_markdown_transformer import AIMarkdownTransformer
            transformer = AIMarkdownTransformer(
                state=flow_processor.runtime_state.state,
                include_variables=True,
                include_history=False,
                graph_nodes=flow_processor.graph_manager.nodes,
                graph_edges=flow_processor.graph_manager.edges,
            )
            milestone_history_md = transformer.transform()
        except Exception as e:
            app_logger.logger.warning(f"生成 milestone history 失败: {e}")
            milestone_history_md = f"# Task Progress\n(Generation failed: {e})"

        # 收集所有事件
        events = []
        final_action = None
        final_metadata = None
        planner_reasoning = ""
        actor_reasoning = ""
        planner_events = []
        actor_events = []

        # 定义事件处理函数（避免重复代码）
        def process_event(event):
            nonlocal final_action, final_metadata, planner_reasoning, actor_reasoning
            event_type = event.get("type", "")
            event_role = event.get("role", "")
            
            if event_type == "cua_delta":
                if event_role == "planner":
                    planner_reasoning += event.get("reasoning", "")
                    planner_events.append(event)
                elif event_role == "actor":
                    actor_reasoning += event.get("reasoning", "")
                    actor_events.append(event)
            elif event_type == "cua_update":
                final_action = event.get("content")
                actor_events.append(event)
            elif event_type == "planner_reasoning_delta":
                planner_reasoning += event.get("content", "")
                planner_events.append(event)
            elif event_type == "actor_reasoning_delta":
                actor_reasoning += event.get("content", "")
                actor_events.append(event)
            elif event_type == "actor_tool_call":
                final_action = event.get("action")
            elif event_type == "metadata":
                final_metadata = event.get("content")

        # V2 架构：直接使用 flow_processor.step()
        app_logger.logger.info("[V2] Using flow_processor.step() - non-streaming")

        # Merge user API keys if provided
        effective_api_keys_ns = api_keys.copy()
        user_api_keys_ns = data.get("user_api_keys")
        if user_api_keys_ns and isinstance(user_api_keys_ns, dict):
            # Log which keys will be replaced (non-streaming)
            replaced_keys_ns = [k for k in user_api_keys_ns.keys() if k in api_keys]
            new_keys_ns = [k for k in user_api_keys_ns.keys() if k not in api_keys]

            app_logger.logger.info(f"[API Keys] 🔑 User API Keys detected (non-streaming):")
            for key_name, key_value in user_api_keys_ns.items():
                masked = f"{key_value[:7]}...{key_value[-4:]}" if len(key_value) > 11 else "***"
                source = "USER (replacing server key)" if key_name in api_keys else "USER (new)"
                app_logger.logger.info(f"  • {key_name}: {masked} ({source})")

            effective_api_keys_ns.update(user_api_keys_ns)

            if replaced_keys_ns:
                app_logger.logger.info(f"[API Keys] ✅ Replaced server keys: {replaced_keys_ns}")
            if new_keys_ns:
                app_logger.logger.info(f"[API Keys] ➕ Added new keys: {new_keys_ns}")
        else:
            app_logger.logger.info(f"[API Keys] 🔧 Using server keys only: {list(api_keys.keys())}")

        async for event in flow_processor.step(
            screenshot_path=screenshot_path,
            uia_data=data.get("uia_data", {}),
            action_history={},
            query=data["query"],
            history_md=milestone_history_md,
            log_folder=log_folder,
            planner_model=data.get("planner_model", "gpt-5.2"),
            planner_api_keys=effective_api_keys_ns,
            actor_model=data.get("actor_model", "gemini-3-flash-preview"),
            attached_files=data.get("attached_files"),  # 传递附件文件
            run_logger=None,  # 非流式端点暂不使用 run_logger
        ):
            events.append(event)
            process_event(event)

        # 构造响应
        response = {
            "status": "success",
            "generated_action": final_action,
            "action_summary": final_metadata.get("action_summary") if final_metadata else "",
            "planner_reasoning": planner_reasoning,
            "actor_reasoning": actor_reasoning,
            "token_usage": final_metadata.get("token_usage") if final_metadata else {},
            "cost_usd": final_metadata.get("cost_usd") if final_metadata else 0.0,
            "complete_flag": any(e.get("type") in ["workflow_complete", "done"] if isinstance(e, dict) else False for e in events),
            "events_count": len(events),
            "langchain_summary": {
                "used_langchain": True,  # 旧架构已移除，始终使用 V2 架构
                "planner_events_count": len(planner_events),
                "actor_events_count": len(actor_events),
                "planner_type": final_metadata.get("planner_type", "v2") if final_metadata else "v2",
                "actor_type": final_metadata.get("actor_type", "v2") if final_metadata else "v2"
            }
        }

        app_logger.log_json(response, "api_response_langchain.json", log_folder)

        return JSONResponse(content=response)

    except HTTPException:
        raise
    except Exception as e:
        app_logger.logger.error(f"Error in generate_action_langchain: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate_action")
async def generate_action(request: Request):
    """
    非流式生成 action (向后兼容)
    直接转发到 V2 端点
    """
    return await generate_action_langchain(request)


# CUA Request 回调端点
@app.post("/ai-run/request-response/{request_id}")
async def receive_request_response(request_id: str, request: Request):
    """
    接收来自 Backend 的 cua_request 数据响应

    职责：
    - 接收 Backend 转发的数据（来自 Local Engine）
    - 解除对应的 Future 阻塞，让 AI Run Node 继续执行
    - 落盘回调数据到 logs/callback_responses/ 目录

    请求体格式:
    {
        "data": {...},  # 成功时的数据（Excel 快照、CAD 图层等）
        "error": null   # 或错误信息字符串
    }

    响应:
    {
        "status": "ok" | "error",
        "request_id": "...",
        "message": "..."  # 可选
    }
    """
    try:
        body = await request.json()
        
        # ===== 落盘回调数据 =====
        _persist_callback_response(request_id, body)

        if body.get("error"):
            # 错误情况 - 拒绝请求
            request_manager.reject_request(request_id, body["error"])
            app_logger.logger.warning(
                f"[AI Run] Request {request_id} failed: {body['error']}"
            )
            return JSONResponse(
                content={
                    "status": "ok",
                    "request_id": request_id,
                    "message": "Error received and propagated to waiting node"
                }
            )
        else:
            # 成功情况 - 解决请求
            data = body.get("data")
            success = request_manager.resolve_request(request_id, data)

            if success:
                app_logger.logger.info(
                    f"[AI Run] Request {request_id} completed successfully, "
                    f"data size: {len(str(data)) if data else 0} bytes"
                )
                return JSONResponse(
                    content={
                        "status": "ok",
                        "request_id": request_id,
                        "message": "Data received and delivered to waiting node"
                    }
                )
            else:
                # 请求不存在或已完成
                app_logger.logger.warning(
                    f"[AI Run] Request {request_id} not found or already completed"
                )
                return JSONResponse(
                    status_code=404,
                    content={
                        "status": "error",
                        "request_id": request_id,
                        "message": "Request not found or already completed"
                    }
                )

    except Exception as e:
        app_logger.logger.error(
            f"[AI Run] Error handling response for {request_id}: {e}",
            exc_info=True
        )
        raise HTTPException(status_code=500, detail=str(e))


def _persist_callback_response(request_id: str, body: dict):
    """
    落盘回调响应数据到全局目录
    
    目录结构: logs/callback_responses/callback_{request_id}_{timestamp}.json
    """
    try:
        callback_dir = os.path.join(RUN_LOG_DIR, "callback_responses")
        os.makedirs(callback_dir, exist_ok=True)
        
        timestamp = datetime.now(UTC_PLUS_8)
        timestamp_str = timestamp.strftime("%y%m%d-%H%M%S_%f")
        
        # 截断 request_id 避免文件名过长
        safe_request_id = request_id.replace("/", "_").replace("\\", "_")[:40]
        filename = f"callback_{safe_request_id}_{timestamp_str}.json"
        
        callback_record = {
            "timestamp": timestamp.isoformat(),
            "request_id": request_id,
            "is_error": bool(body.get("error")),
            "error": body.get("error"),
            "has_data": body.get("data") is not None,
            "data_preview": _truncate_for_log(body.get("data")),
            "raw_body": body,
        }
        
        file_path = os.path.join(callback_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(callback_record, f, ensure_ascii=False, indent=2)
        
        app_logger.logger.info(f"[AI Run] Callback response persisted: {file_path}")
        
    except Exception as e:
        app_logger.logger.warning(f"[AI Run] Failed to persist callback response: {e}")


def _truncate_for_log(data: any, max_length: int = 500) -> any:
    """
    截断数据用于日志记录
    """
    if data is None:
        return None
    
    data_str = json.dumps(data, ensure_ascii=False) if not isinstance(data, str) else data
    if len(data_str) > max_length:
        return data_str[:max_length] + f"... (truncated, total {len(data_str)} chars)"
    return data


# 旧的配置管理端点已移除（set_planner_mode）
# V2 架构不再需要动态切换 planner 模式


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8001))  # 使用不同的端口避免冲突
    app_logger.logger.info(f"Starting AI_Run LangChain Async Streaming server on port {port}")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        log_level="info",
        access_log=True,
    )