import asyncio
import json
import os
import traceback
import uuid

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.agent_schema import ChatRequest
from app.services.agent.cua_agent import CUAAgent
from app.services.agent.cua.step_logger import CUAStepLogger
from app.services.project import ProjectManager

router = APIRouter()

LOCAL_ENGINE_URL = os.getenv("LOCAL_ENGINE_URL", "http://localhost:8324")

# CUA 循环的最大迭代次数，防止无限循环
MAX_CUA_ITERATIONS = 20
# 每次操作后等待的时间（秒）
ACTION_WAIT_TIME = 1.0


@router.post("/computer-use")
async def computer_use_chat(request: ChatRequest):
    """
    Dedicated Endpoint for Computer Use Agent.
    Directly interfaces with OpenAI's CUA model without LangGraph overhead.
    Supports image inputs for closed-loop control.
    """
    try:
        # Initialize Dedicated CUA Agent
        # 检查是否使用 AI_Run 模式
        if request.use_ai_run:
            agent = CUAAgent(
                provider="ai_run",
                use_ai_run=True,
                ai_run_url=request.ai_run_url or "http://localhost:8001"
            )
            print(f"[INFO] Computer Use API: Using AI_Run mode, url={request.ai_run_url or 'http://localhost:8001'}")
        else:
            # 传统模式：从环境变量读取提供商，默认为 "openai"
            cua_provider = os.getenv("CUA_PROVIDER", "openai").lower()
            print(f"[DEBUG] Computer Use API: CUA_PROVIDER={cua_provider} (from env: {os.getenv('CUA_PROVIDER', 'NOT SET')})")
            
            # 根据提供商设置默认模型
            if cua_provider == "gemini":
                cua_model = os.getenv("CUA_MODEL", "gemini-2.5-computer-use-preview-10-2025")
                # 从环境变量读取排除的函数列表（可选）
                excluded_functions = os.getenv("CUA_EXCLUDED_FUNCTIONS")
                excluded_functions_list = excluded_functions.split(",") if excluded_functions else None
                agent = CUAAgent(
                    provider="gemini",
                    model=cua_model,
                    excluded_predefined_functions=excluded_functions_list
                )
                print(f"[INFO] Computer Use API: Using Gemini provider, model={cua_model}")
            else:
                # 默认使用 OpenAI
                cua_model = os.getenv("CUA_MODEL", "computer-use-preview")
                agent = CUAAgent(
                    provider="openai",
                    model=cua_model
                )
                print(f"[INFO] Computer Use API: Using OpenAI provider, model={cua_model}")
        
        session_id = request.session_id or str(uuid.uuid4())
        user_id = request.user_id or "anonymous_user"

        async def _get_screen_resolution() -> tuple[int, int]:
            """
            获取本地屏幕分辨率
            """
            url = f"{LOCAL_ENGINE_URL}/screen_info"
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(10.0, connect=5.0),
                    trust_env=False,
                ) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        data = resp.json()
                        width = data.get("width", 1920)
                        height = data.get("height", 1080)
                        print(f"[DEBUG] _get_screen_resolution: {width}x{height}")
                        return (width, height)
            except Exception as e:
                print(f"[DEBUG] _get_screen_resolution: failed ({e}), using default 1920x1080")
            return (1920, 1080)

        async def _capture_initial_screenshot() -> str | None:
            """
            在每次 CUA 调用前，先通过本地 Computer Use 引擎抓一张当前屏幕截图，
            并把返回的 base64 作为 CUA 的图像输入之一。
            """
            url = f"{LOCAL_ENGINE_URL}/execute_computer_use"
            print(f"[DEBUG] _capture_initial_screenshot: requesting {url}")
            try:
                # 使用 trust_env=False 绕过系统代理，避免代理超时/断连问题
                # 增加超时时间，因为截图数据可能很大（~1-2MB）
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(60.0, connect=10.0),
                    trust_env=False,  # 不使用系统代理
                ) as client:
                    resp = await client.post(
                        url,
                        json={"actions": [{"type": "screenshot"}]},
                    )
                    print(f"[DEBUG] _capture_initial_screenshot: status={resp.status_code}")
                    resp.raise_for_status()
                    data = resp.json()
                    print(f"[DEBUG] _capture_initial_screenshot: response keys={list(data.keys()) if isinstance(data, dict) else type(data)}")
                    
                if not isinstance(data, dict):
                    print(f"[DEBUG] _capture_initial_screenshot: data is not dict, returning None")
                    return None
                results = data.get("results") or []
                print(f"[DEBUG] _capture_initial_screenshot: got {len(results)} results")
                for i, r in enumerate(results):
                    if not isinstance(r, dict):
                        continue
                    ok = r.get("ok")
                    result = r.get("result") or {}
                    result_type = result.get("type") if isinstance(result, dict) else None
                    has_image = bool(result.get("image_base64")) if isinstance(result, dict) else False
                    print(f"[DEBUG] _capture_initial_screenshot: result[{i}] ok={ok}, type={result_type}, has_image={has_image}")
                    if ok and result_type == "screenshot" and has_image:
                        img_len = len(result["image_base64"])
                        print(f"[DEBUG] _capture_initial_screenshot: SUCCESS, image_base64 length={img_len}")
                        return result["image_base64"]
                print(f"[DEBUG] _capture_initial_screenshot: no valid screenshot found in results")
            except Exception as e:
                print(f"[DEBUG] _capture_initial_screenshot: EXCEPTION: {type(e).__name__}: {e}")
                traceback.print_exc()
            return None

        async def _execute_action(action: dict) -> dict | None:
            """
            执行单个动作并返回结果
            """
            url = f"{LOCAL_ENGINE_URL}/execute_computer_use"
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(60.0, connect=10.0),
                    trust_env=False,
                ) as client:
                    resp = await client.post(url, json={"actions": [action]})
                    resp.raise_for_status()
                    return resp.json()
            except Exception as e:
                print(f"[DEBUG] _execute_action: EXCEPTION: {e}")
                return None

        async def event_generator():
            try:
                # 用户的原始任务
                user_task = request.message
                
                # 初始化 ProjectManager（统一管理项目文件）
                project = ProjectManager.create_new_task(
                    workflow_id=session_id,
                    user_id=user_id,
                    name=f"CUA Task: {user_task[:50]}...",
                )
                task_id = project.task_id
                
                # 初始化 Step Logger（使用 ProjectManager）
                step_logger = CUAStepLogger(project_manager=project)
                step_logger.start_task()
                
                yield json.dumps({"type": "token", "content": f"🎯 任务: {user_task}\n\n"}) + "\n"
                yield json.dumps({"type": "token", "content": f"📁 Task ID: {task_id}\n\n"}) + "\n"
                yield json.dumps({"type": "token", "content": f"📂 Project Dir: {project.root_dir}\n\n"}) + "\n"
                
                if request.use_ai_run:
                    # AI_Run 模式：直接流式执行，AI_Run 内部处理循环
                    yield json.dumps({"type": "token", "content": "🤖 使用 AI_Run 模式执行...\n\n"}) + "\n"
                    
                    # 获取初始截图
                    screenshot = await _capture_initial_screenshot()
                    images = [screenshot] if screenshot else request.images or []
                    
                    async for event in agent.a_run(
                        input_text=user_task,
                        session_id=session_id,
                        user_id=user_id,
                        images=images
                    ):
                        # 转换 AI_Run 事件到传统格式
                        if event.get("type") == "cua_thinking":
                            yield json.dumps({"type": "token", "content": event.get("content", "")}) + "\n"
                        elif event.get("type") == "cua_action":
                            action = event.get("action", {})
                            action_desc = f"🖱️ 执行: {action.get('type', 'unknown')}"
                            yield json.dumps({"type": "token", "content": f"\n{action_desc}\n"}) + "\n"
                        elif event.get("type") == "cua_complete":
                            yield json.dumps({"type": "token", "content": "\n✅ 任务已完成！\n"}) + "\n"
                        elif event.get("type") == "error":
                            yield json.dumps({"type": "error", "content": event.get("content")}) + "\n"
                    
                    yield json.dumps({"type": "status", "content": "Done"}) + "\n"
                    return
                
                # 传统模式：外层循环控制
                # 获取屏幕分辨率
                screen_width, screen_height = await _get_screen_resolution()
                
                # 消息历史，用于多轮对话
                conversation_history = []
                
                for iteration in range(MAX_CUA_ITERATIONS):
                    print(f"\n[DEBUG] ========== CUA Iteration {iteration + 1}/{MAX_CUA_ITERATIONS} ==========")
                    yield json.dumps({"type": "token", "content": f"--- 第 {iteration + 1} 步 ---\n"}) + "\n"
                    
                    # 1. 截图获取当前屏幕状态
                    screenshot = await _capture_initial_screenshot()
                    if not screenshot:
                        yield json.dumps({"type": "error", "content": "无法获取屏幕截图"}) + "\n"
                        break
                    
                    # 2. 构建当前轮的输入
                    # 第一轮：用户任务 + 截图
                    # 后续轮：基于之前的对话历史继续
                    current_images = [screenshot]
                    
                    if iteration == 0:
                        current_message = user_task
                    else:
                        # 后续轮次，告诉 AI 继续执行任务
                        current_message = "请继续执行任务。如果任务已完成，请回复 'TASK_COMPLETED'。"
                    
                    reasoning_buffer = ""
                    action_to_execute = None
                    task_completed = False
                    
                    print(f"[DEBUG] event_generator: calling agent.a_run with screen={screen_width}x{screen_height}")
                    
                    # 3. 调用 AI 进行推理
                    async for event in agent.a_run(
                        current_message,
                        messages=conversation_history.copy(),
                        images=current_images,
                        session_id=session_id,
                        user_id=user_id,
                        display_width=screen_width,
                        display_height=screen_height,
                        environment="windows",
                        task_id=task_id,
                        project_manager=project,
                    ):
                        event_type = event.get("type")
                        
                        if event_type == "reasoning_delta":
                            content = event.get("content", "")
                            if content:
                                yield json.dumps({"type": "token", "content": content}) + "\n"
                                reasoning_buffer += content
                                
                                # 检查是否任务完成
                                if "TASK_COMPLETED" in reasoning_buffer.upper():
                                    task_completed = True
                                
                        elif event_type == "tool_call":
                            action = event.get("action")
                            if action:
                                action_to_execute = action
                                
                        elif event_type == "error":
                            yield json.dumps({"type": "error", "content": event.get("content")}) + "\n"
                    
                    # 4. 检查是否任务完成
                    if task_completed or "TASK_COMPLETED" in reasoning_buffer.upper():
                        # 记录任务完成
                        try:
                            step_logger.log_step(
                                screenshot_base64=screenshot,
                                observation="任务已完成",
                                reasoning=reasoning_buffer,
                                action="TASK_COMPLETED",
                                is_completed=True,
                                current_state={"iteration": iteration + 1},
                                node_completion_summary="任务成功完成",
                                status="success",
                                error_message=None,
                                node_id=f"step_{iteration + 1}",
                                node_type="end",
                            )
                        except Exception as e:
                            print(f"[DEBUG] StepLogger error: {e}")
                        
                        yield json.dumps({"type": "token", "content": "\n\n✅ 任务已完成！\n"}) + "\n"
                        break
                    
                    # 5. 如果没有动作要执行，说明 AI 可能卡住了或任务完成
                    if not action_to_execute:
                        # 记录无动作状态
                        try:
                            step_logger.log_step(
                                screenshot_base64=screenshot,
                                observation="AI 没有返回操作指令",
                                reasoning=reasoning_buffer,
                                action="NO_ACTION",
                                is_completed=True,
                                current_state={"iteration": iteration + 1},
                                node_completion_summary="任务可能已完成或遇到问题",
                                status="warning",
                                error_message="AI 没有返回操作指令",
                                node_id=f"step_{iteration + 1}",
                                node_type="end",
                            )
                        except Exception as e:
                            print(f"[DEBUG] StepLogger error: {e}")
                        
                        yield json.dumps({"type": "token", "content": "\n\n⚠️ AI 没有返回操作指令，任务可能已完成或遇到问题。\n"}) + "\n"
                        break
                    
                    # 6. 执行动作（在后端执行，不发给前端重复执行）
                    mapped_action = {"type": action_to_execute.get("action_type")}
                    for k, v in action_to_execute.items():
                        if k != "action_type" and v is not None:
                            mapped_action[k] = v
                    
                    # 通知前端正在执行什么操作（仅显示，不执行）
                    action_desc = f"🖱️ 执行: {mapped_action.get('type')}"
                    if mapped_action.get('type') == 'click':
                        action_desc += f" at ({mapped_action.get('x')}, {mapped_action.get('y')})"
                    elif mapped_action.get('type') == 'type':
                        text = mapped_action.get('text', '')
                        action_desc += f" '{text[:30]}{'...' if len(text) > 30 else ''}'"
                    elif mapped_action.get('type') == 'key':
                        action_desc += f" [{mapped_action.get('key')}]"
                    
                    yield json.dumps({"type": "token", "content": f"\n{action_desc}\n"}) + "\n"
                    
                    # 在后端执行动作
                    print(f"[DEBUG] Executing action: {mapped_action}")
                    result = await _execute_action(mapped_action)
                    if result:
                        print(f"[DEBUG] Action result: {result.get('status')}")
                    
                    # 7. 更新对话历史（只保留文本，不保留截图，因为 CUA 只支持单张图片）
                    # 添加用户消息（不包含截图）
                    conversation_history.append({
                        "role": "user",
                        "content": current_message
                    })
                    # 添加助手的响应（包含执行的动作信息）
                    action_summary = f"{mapped_action.get('type')}"
                    if mapped_action.get('type') == 'click':
                        action_summary += f" @ ({mapped_action.get('x')}, {mapped_action.get('y')})"
                    elif mapped_action.get('type') == 'type':
                        action_summary += f" '{mapped_action.get('text', '')[:50]}'"
                    elif mapped_action.get('type') == 'key':
                        action_summary += f" [{mapped_action.get('key')}]"
                    
                    conversation_history.append({
                        "role": "assistant", 
                        "content": f"{reasoning_buffer}\n[已执行: {action_summary}]"
                    })
                    
                    # 8. RAG 落盘：记录这一步的信息
                    try:
                        step_logger.log_step(
                            screenshot_base64=screenshot,
                            observation=f"屏幕截图已获取，分辨率 {screen_width}x{screen_height}",
                            reasoning=reasoning_buffer,
                            action=action_summary,
                            is_completed=False,
                            current_state={
                                "iteration": iteration + 1,
                                "action": mapped_action,
                            },
                            node_completion_summary=f"执行了 {action_summary}",
                            status="success",
                            error_message=None,
                            node_id=f"step_{iteration + 1}",
                            node_type="action",
                        )
                    except Exception as e:
                        print(f"[DEBUG] StepLogger error: {e}")
                    
                    # 9. 等待动作生效
                    yield json.dumps({"type": "token", "content": f"\n⏳ 等待 {ACTION_WAIT_TIME} 秒...\n\n"}) + "\n"
                    await asyncio.sleep(ACTION_WAIT_TIME)
                
                else:
                    # 达到最大迭代次数
                    yield json.dumps({"type": "token", "content": f"\n\n⚠️ 已达到最大迭代次数 ({MAX_CUA_ITERATIONS})，任务可能未完成。\n"}) + "\n"
                
                yield json.dumps({"type": "status", "content": "Done"}) + "\n"

            except Exception as e:
                error_msg = f"CUA Error: {str(e)}"
                print(error_msg)
                traceback.print_exc()
                yield json.dumps({"type": "error", "content": error_msg}) + "\n"

        return StreamingResponse(event_generator(), media_type="application/x-ndjson")

    except Exception as e:
        print("!!! CRITICAL ERROR IN CUA ENDPOINT !!!")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

