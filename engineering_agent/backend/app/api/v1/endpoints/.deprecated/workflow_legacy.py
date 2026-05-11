"""
Workflow API 端点

提供基于 JSON 配置的工作流执行和优化功能
支持 V2 消息格式（message-schema-v2.md）
"""

import asyncio
import json
import traceback
import uuid
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.services.workflow import (
    WorkflowConfig,
    WorkflowExecutor,
    WorkflowPlanner,
    create_cua_then_rag_workflow,
    create_channel_comparison_workflow,
    WorkflowInteractionManager,
)
from app.services.workflow.event_adapter import EventAdapterV2, create_adapter
from app.services.project import ProjectManager

router = APIRouter()


# ==================== Request/Response Models ====================

class WorkflowCallbackRequest(BaseModel):
    """工作流回调请求"""
    result: Optional[Any] = Field(None, description="客户端执行结果")
    status: str = Field("success", description="执行状态: success/error")
    error: Optional[str] = Field(None, description="错误信息")


class WorkflowExecuteRequest(BaseModel):
    """执行工作流请求"""
    message: str = Field(..., description="用户输入")
    workflow_json: Optional[str] = Field(None, description="工作流 JSON 配置（可选）")
    template_id: Optional[str] = Field("channel_comparison", description="工作流模板ID: 'cua_rag' 或 'channel_comparison'")
    task_id: Optional[str] = Field(None, description="任务 ID（用于 RAG）")
    session_id: Optional[str] = Field(None, description="会话 ID")
    user_id: Optional[str] = Field(None, description="用户 ID")
    plan_first: bool = Field(True, description="是否先让 AI 优化工作流配置")
    use_v2_events: bool = Field(True, description="是否使用 V2 事件格式")
    # AI_Run 集成参数
    use_ai_run_cua: bool = Field(False, description="CUA步骤是否使用 AI_Run 后端")
    ai_run_url: Optional[str] = Field(None, description="AI_Run 服务 URL")


class WorkflowPlanRequest(BaseModel):
    """优化工作流请求"""
    workflow_json: str = Field(..., description="原始工作流 JSON 配置")
    instruction: str = Field(..., description="优化指令")


class WorkflowCreateRequest(BaseModel):
    """从描述创建工作流请求"""
    description: str = Field(..., description="工作流的自然语言描述")


# ==================== API Endpoints ====================

@router.post("/workflow/callback/{request_id}")
async def workflow_callback(request_id: str, request: WorkflowCallbackRequest):
    """
    接收客户端回调结果
    
    用于在远程执行模式下，客户端（Frontend/LocalEngine）将执行结果（如截图、动作执行状态）返回给服务端
    """
    manager = WorkflowInteractionManager()
    
    # 构造结果对象
    result_data = request.result
    if request.status == "error":
        result_data = {"status": "error", "error": request.error}
    elif isinstance(result_data, dict):
        if "status" not in result_data:
            result_data["status"] = "success"
    else:
        # 如果 result 不是 dict，包装一下
        result_data = {"status": "success", "result": result_data}

    if manager.submit_result(request_id, result_data):
        return {"status": "ok"}
    
    raise HTTPException(status_code=404, detail="Request ID not found or already processed")


@router.post("/workflow")
async def execute_workflow(request: WorkflowExecuteRequest):
    """
    执行工作流
    
    流程：
    1. 如果 plan_first=True，先让 AI 根据用户输入优化工作流配置
    2. 然后按照配置依次执行各个 Agent/Node
    
    事件格式：
    - use_v2_events=True（默认）: 使用 V2 消息格式（message-schema-v2.md）
    - use_v2_events=False: 使用旧格式（兼容模式）
    """
    try:
        session_id = request.session_id or str(uuid.uuid4())
        user_id = request.user_id or "anonymous"
        use_v2 = request.use_v2_events
        
        # 获取或创建工作流配置
        if request.workflow_json:
            workflow = WorkflowConfig.from_json(request.workflow_json)
        elif request.template_id:
            # 优先从 workflow_templates 目录加载
            from pathlib import Path
            template_path = Path(__file__).parent.parent.parent.parent / "workflow_templates" / f"{request.template_id}.json"
            
            if template_path.exists():
                with open(template_path, "r", encoding="utf-8") as f:
                    workflow_data = json.load(f)
                workflow = WorkflowConfig.from_dict(workflow_data)
                
                # 更新 task_id (如果是 RAGNode)
                if request.task_id:
                    for step in workflow.steps:
                        if step.name == "RAGNode" and "task_id" in step.config:
                            step.config["task_id"] = request.task_id
            
            # 向后兼容：尝试加载旧的示例或硬编码的模板
            elif request.template_id == "channel_comparison":
                # 使用渠道比选报告工作流
                workflow = create_channel_comparison_workflow(task_id=request.task_id)
            elif request.template_id == "channel_comparison_export":
                # 使用带导出的渠道比选报告工作流
                examples_dir = Path(__file__).parent.parent.parent.parent / "services" / "workflow" / "examples"
                export_json_path = examples_dir / "channel_comparison_export.json"
                if export_json_path.exists():
                    with open(export_json_path, "r", encoding="utf-8") as f:
                        workflow_data = json.load(f)
                    workflow = WorkflowConfig.from_dict(workflow_data)
                    # 更新 task_id (如果是 RAGNode)
                    if request.task_id:
                        for step in workflow.steps:
                            if step.name == "RAGNode" and "task_id" in step.config:
                                step.config["task_id"] = request.task_id
                else:
                    raise HTTPException(status_code=404, detail="Template not found")
            else:
                 # 默认使用 CUA + RAG 工作流
                workflow = create_cua_then_rag_workflow(task_id=request.task_id)
        else:
            # 默认使用 CUA + RAG 工作流
            workflow = create_cua_then_rag_workflow(task_id=request.task_id)
        
        # 创建执行器和优化器
        executor = WorkflowExecutor()
        planner = WorkflowPlanner()
        interaction_manager = WorkflowInteractionManager()
        
        # 创建 ProjectManager（统一管理项目文件）
        project = ProjectManager.create_new_task(
            workflow_id=session_id,
            user_id=user_id,
            name=f"Workflow: {request.message[:50]}...",
        )
        
        # 创建 V2 事件适配器
        adapter = create_adapter() if use_v2 else None
        
        async def event_generator():
            try:
                # 发送项目信息
                project_info_event = {
                    "type": "project_info",
                    "content": {
                        "task_id": project.task_id,
                        "project_dir": project.root_dir,
                    }
                }
                yield json.dumps(project_info_event) + "\n"
                
                current_workflow = workflow
                
                # 阶段1: 如果需要，先让 AI 优化工作流
                if request.plan_first:
                    plan_start_event = {
                        "type": "plan_start",
                        "content": "正在根据您的需求优化工作流配置..."
                    }
                    
                    if use_v2 and adapter:
                        for v2_event in adapter.adapt(plan_start_event):
                            yield json.dumps(v2_event) + "\n"
                    else:
                        yield json.dumps(plan_start_event) + "\n"
                    
                    try:
                        # 根据用户输入优化工作流
                        current_workflow = await planner.plan(
                            workflow,
                            request.message
                        )
                        
                        plan_complete_event = {
                            "type": "plan_complete",
                            "content": {
                                "workflow_name": current_workflow.name,
                                "steps": [s.id for s in current_workflow.steps],
                                "workflow_json": current_workflow.to_dict(),
                            }
                        }
                        
                        if use_v2 and adapter:
                            for v2_event in adapter.adapt(plan_complete_event):
                                yield json.dumps(v2_event) + "\n"
                        else:
                            yield json.dumps(plan_complete_event) + "\n"
                        
                    except Exception as e:
                        plan_error_event = {
                            "type": "plan_error",
                            "content": f"工作流优化失败，使用默认配置: {str(e)}"
                        }
                        
                        if use_v2 and adapter:
                            for v2_event in adapter.adapt(plan_error_event):
                                yield json.dumps(v2_event) + "\n"
                        else:
                            yield json.dumps(plan_error_event) + "\n"
                        
                        # 使用原始工作流继续
                        current_workflow = workflow
                
                # 阶段2: 执行工作流
                execute_start_event = {
                    "type": "execute_start",
                    "content": f"### 开始执行任务:\n"
                }
                
                if use_v2 and adapter:
                    # V2 模式：转换为 text 事件
                    yield json.dumps({
                        "type": "text",
                        "delta": "### 开始执行任务:\n\n"
                    }) + "\n"
                else:
                    yield json.dumps(execute_start_event) + "\n"
                
                # 执行工作流并转换事件
                async for event in executor.execute(
                    current_workflow,
                    request.message,
                    project=project,
                    use_ai_run_cua=request.use_ai_run_cua,
                    ai_run_url=request.ai_run_url,
                    session_id=session_id,
                    user_id=user_id,
                    interaction_manager=interaction_manager,
                ):
                    if use_v2 and adapter:
                        # V2 模式：转换事件
                        v2_events = adapter.adapt(event)
                        for v2_event in v2_events:
                            yield json.dumps(v2_event) + "\n"
                    else:
                        # 兼容模式：直接输出原始事件
                        yield json.dumps(event) + "\n"
                
                # 结束时清理
                if use_v2 and adapter:
                    for final_event in adapter.finalize():
                        yield json.dumps(final_event) + "\n"
                
            except Exception as e:
                error_msg = f"Workflow Error: {str(e)}"
                print(error_msg)
                traceback.print_exc()
                
                if use_v2:
                    yield json.dumps({
                        "type": "error",
                        "message": error_msg
                    }) + "\n"
                else:
                    yield json.dumps({"type": "error", "content": error_msg}) + "\n"
        
        return StreamingResponse(event_generator(), media_type="application/x-ndjson")
    
    except Exception as e:
        print("!!! CRITICAL ERROR IN WORKFLOW ENDPOINT !!!")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/workflow/plan")
async def plan_workflow(request: WorkflowPlanRequest):
    """
    使用 AI 优化工作流配置
    """
    try:
        workflow = WorkflowConfig.from_json(request.workflow_json)
        planner = WorkflowPlanner()
        
        async def event_generator():
            try:
                async for event in planner.plan_stream(workflow, request.instruction):
                    yield json.dumps(event) + "\n"
            except Exception as e:
                yield json.dumps({"type": "error", "content": str(e)}) + "\n"
        
        return StreamingResponse(event_generator(), media_type="application/x-ndjson")
    
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/workflow/create")
async def create_workflow(request: WorkflowCreateRequest):
    """
    从自然语言描述创建工作流
    """
    try:
        planner = WorkflowPlanner()
        
        async def event_generator():
            try:
                yield json.dumps({
                    "type": "status",
                    "content": "正在根据描述创建工作流..."
                }) + "\n"
                
                workflow = await planner.create_from_description(request.description)
                
                yield json.dumps({
                    "type": "workflow_created",
                    "content": workflow.to_dict()
                }) + "\n"
                
                yield json.dumps({"type": "status", "content": "Done"}) + "\n"
                
            except Exception as e:
                yield json.dumps({"type": "error", "content": str(e)}) + "\n"
        
        return StreamingResponse(event_generator(), media_type="application/x-ndjson")
    
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/workflow/templates")
async def get_workflow_templates():
    """
    获取可用的工作流模板
    """
    templates = []
    
    # 1. 从 workflow_templates 目录加载
    from pathlib import Path
    templates_dir = Path(__file__).parent.parent.parent.parent / "workflow_templates"
    if templates_dir.exists():
        for json_file in templates_dir.glob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    templates.append({
                        "id": json_file.stem,
                        "name": data.get("name", json_file.stem),
                        "description": data.get("description", ""),
                        "workflow": data,
                    })
            except Exception as e:
                print(f"Error loading template {json_file}: {e}")

    # 2. 加载旧的示例模板 (向后兼容)
    examples_dir = Path(__file__).parent.parent.parent.parent / "services" / "workflow" / "examples"
    
    export_workflow = None
    export_json_path = examples_dir / "channel_comparison_export.json"
    if export_json_path.exists():
        with open(export_json_path, "r", encoding="utf-8") as f:
            export_workflow = json.load(f)

    # 检查 ID 是否冲突，避免重复
    existing_ids = {t["id"] for t in templates}
    
    if "cua_rag" not in existing_ids:
        templates.append({
            "id": "cua_rag",
            "name": "CUA + RAG 工作流 (Legacy)",
            "description": "先使用 Computer Use Agent 执行操作，再使用 RAG 生成报告",
            "workflow": create_cua_then_rag_workflow().to_dict(),
        })
        
    if "channel_comparison_legacy" not in existing_ids and "channel_comparison" not in existing_ids:
        templates.append({
            "id": "channel_comparison_legacy",
            "name": "渠道比选报告 (Legacy)",
            "description": "使用【91卫图助手】软件获取线路信息，通过RAG检索数据并生成比选报告",
            "workflow": create_channel_comparison_workflow().to_dict(),
        })
    
    if export_workflow and "channel_comparison_export" not in existing_ids:
        templates.append({
            "id": "channel_comparison_export",
            "name": "渠道比选报告 (带导出/Legacy)",
            "description": "生成渠道比选报告并导出为 Word 文档",
            "workflow": export_workflow,
        })
        
    return {"templates": templates}


@router.get("/workflow/components")
async def get_available_components():
    """
    获取可用的 Agent 和 Node 组件
    """
    components = {
        "agents": [
            {
                "name": "CUAAgent",
                "description": "Computer Use Agent，用于控制计算机执行操作",
                "config_schema": {
                    "provider": {"type": "string", "default": "openai"},
                    "model": {"type": "string", "default": "gpt-5.1"},
                },
            },
            {
                "name": "GeneralAgent",
                "description": "通用 Agent，用于处理一般任务",
                "config_schema": {
                    "model": {"type": "string", "default": "gpt-5.1"},
                },
            },
        ],
        "nodes": [
            {
                "name": "RAGNode",
                "description": "RAG 检索增强生成节点",
                "config_schema": {
                    "task_id": {"type": "string", "default": None},
                    "top_k": {"type": "integer", "default": 1},
                    "expand_query": {"type": "boolean", "default": True},
                    "include_images": {"type": "boolean", "default": True},
                },
            },
            {
                "name": "ExportNode",
                "description": "将 Markdown 导出为 Word 文档",
                "config_schema": {
                    "output_dir": {"type": "string", "default": "exports"},
                    "filename_template": {"type": "string", "default": "report_{timestamp}.docx"},
                    "include_images": {"type": "boolean", "default": True},
                    "filename": {"type": "string", "default": None},
                },
            },
        ],
    }
    return components




