"""
Workflow Executor - 工作流执行器

按照 JSON 配置依次执行各个 Agent/Node
"""

import asyncio
import json
import logging
import os
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional

import httpx

from .models import (
    InputType,
    StepType,
    WorkflowConfig,
    WorkflowStep,
)
from app.services.project import ProjectManager
from app.services.agent.cua.step_logger import CUAStepLogger
from .interaction_manager import WorkflowInteractionManager

logger = logging.getLogger(__name__)

# CUA 执行配置
LOCAL_ENGINE_URL = os.getenv("LOCAL_ENGINE_URL", "http://localhost:8324")
MAX_CUA_ITERATIONS = 20
ACTION_WAIT_TIME = 1.0


class WorkflowExecutor:
    """
    工作流执行器
    
    根据 WorkflowConfig 配置，依次执行各个 Agent/Node
    """
    
    def __init__(self):
        # 注册的 Agent/Node 工厂函数
        self._agent_factories: Dict[str, Callable] = {}
        self._node_factories: Dict[str, Callable] = {}
        
        # 注册默认的 Agent 和 Node
        self._register_defaults()
    
    def _register_defaults(self):
        """注册默认的 Agent 和 Node"""
        # 延迟导入，避免循环依赖
        def create_cua_agent(**config):
            from app.services.agent.cua_agent import CUAAgent
            # 优先使用环境变量 CUA_PROVIDER（如果设置了），否则使用 config 中的 provider，最后默认 openai
            env_provider = os.getenv("CUA_PROVIDER")
            if env_provider:
                config["provider"] = env_provider.lower()
                logger.info(f"[Workflow] CUAAgent: Overriding provider with env CUA_PROVIDER={env_provider}")
            elif "provider" not in config:
                config["provider"] = "openai"
                logger.info(f"[Workflow] CUAAgent: Using default provider: openai")
            else:
                logger.info(f"[Workflow] CUAAgent: Using provider from config: {config.get('provider')}")
            
            # 如果使用 Gemini，需要处理 excluded_predefined_functions
            if config.get("provider") == "gemini":
                if "excluded_predefined_functions" not in config:
                    excluded_functions = os.getenv("CUA_EXCLUDED_FUNCTIONS")
                    if excluded_functions:
                        config["excluded_predefined_functions"] = excluded_functions.split(",")
                        logger.info(f"[Workflow] CUAAgent: Using excluded functions from env: {config['excluded_predefined_functions']}")
                
                # 如果 model 是 OpenAI 的模型名称，或者没有指定，则使用 Gemini 的默认模型
                if "model" not in config or config.get("model") == "computer-use-preview":
                    config["model"] = os.getenv("CUA_MODEL", "gemini-2.5-computer-use-preview-10-2025")
                    logger.info(f"[Workflow] CUAAgent: Overriding model to Gemini default: {config['model']}")
            
            # 如果没有指定 model 且不是 Gemini，根据 provider 设置默认值
            if "model" not in config:
                if config.get("provider") == "openai":
                    config["model"] = os.getenv("CUA_MODEL", "computer-use-preview")
            
            return CUAAgent(**config)
        
        def create_general_agent(**config):
            from app.services.agent.general_agent import GeneralAgent
            return GeneralAgent(**config)
        
        def create_rag_node(**config):
            from app.services.nodes.rag_node import RAGNode, RAGNodeConfig
            # 提取 RAGNodeConfig 支持的参数
            config_params = {}
            run_params = {}
            
            # RAGNodeConfig 实际支持的参数（只有这 3 个）
            config_keys = ['temperature', 'top_k', 'max_queries']
            
            for key, value in config.items():
                if key in config_keys:
                    config_params[key] = value
                else:
                    # task_id, expand_query, include_images 等是 run() 方法的参数
                    run_params[key] = value
            
            node_config = RAGNodeConfig(**config_params) if config_params else RAGNodeConfig()
            node = RAGNode(node_config)
            # 保存 run 参数供后续使用
            node._run_params = run_params
            return node

        def create_export_node(**config):
            from app.services.nodes.export_node import ExportNode, ExportNodeConfig
            
            # 分离 init 参数和 run 参数
            init_params = {}
            run_params = {}
            # ExportNodeConfig 的字段
            init_keys = ['output_dir', 'filename_template', 'include_images', 'image_width_inches']
            
            for k, v in config.items():
                if k in init_keys:
                    init_params[k] = v
                else:
                    run_params[k] = v
            
            node_config = ExportNodeConfig(**init_params)
            node = ExportNode(node_config)
            node._run_params = run_params
            return node
        
        # 注册 Agents
        self.register_agent("CUAAgent", create_cua_agent)
        self.register_agent("GeneralAgent", create_general_agent)
        
        # 注册 Nodes
        self.register_node("RAGNode", create_rag_node)
        self.register_node("ExportNode", create_export_node)
    
    def register_agent(self, name: str, factory: Callable):
        """注册一个 Agent 工厂函数"""
        self._agent_factories[name] = factory
        logger.info(f"[Workflow] 注册 Agent: {name}")
    
    def register_node(self, name: str, factory: Callable):
        """注册一个 Node 工厂函数"""
        self._node_factories[name] = factory
        logger.info(f"[Workflow] 注册 Node: {name}")
    
    def _create_component(self, step: WorkflowStep, use_ai_run_cua: bool = False, ai_run_url: Optional[str] = None):
        """根据步骤配置创建 Agent 或 Node 实例"""
        if step.type == StepType.AGENT:
            if step.name not in self._agent_factories:
                raise ValueError(f"未注册的 Agent: {step.name}")
            
            # 如果是 CUAAgent 且启用了 AI_Run，添加 AI_Run 参数
            config = step.config.copy()
            if step.name == "CUAAgent" and use_ai_run_cua:
                config["use_ai_run"] = True
                if ai_run_url:
                    config["ai_run_url"] = ai_run_url
                logger.info(f"[Workflow] CUAAgent: 启用 AI_Run 模式, URL: {ai_run_url or 'default'}")
            
            return self._agent_factories[step.name](**config)
        else:
            if step.name not in self._node_factories:
                raise ValueError(f"未注册的 Node: {step.name}")
            return self._node_factories[step.name](**step.config)
    
    def _resolve_input(
        self,
        step: WorkflowStep,
        user_input: str,
        step_results: Dict[str, Any],
    ) -> str:
        """解析步骤的输入"""
        input_config = step.input
        
        if input_config.type == InputType.USER_INPUT:
            return user_input
        
        elif input_config.type == InputType.STATIC:
            return input_config.value or ""
        
        elif input_config.type == InputType.PREVIOUS_STEP:
            step_id = input_config.step_id
            if step_id and step_id in step_results:
                result = step_results[step_id]
                # 如果结果是字典，尝试提取文本内容
                if isinstance(result, dict):
                    return result.get("text", result.get("content", str(result)))
                return str(result)
            else:
                logger.warning(f"[Workflow] 找不到步骤 {step_id} 的结果，使用空字符串")
                return ""
        
        elif input_config.type == InputType.COMBINED:
            template = input_config.template or "{user_input}"
            # 替换模板变量
            result = template.replace("{user_input}", user_input)
            for key, value in step_results.items():
                if isinstance(value, dict):
                    value_str = value.get("text", value.get("content", str(value)))
                else:
                    value_str = str(value)
                result = result.replace(f"{{{key}}}", value_str)
            return result
        
        return user_input
    
    async def _get_screen_resolution(self) -> tuple[int, int]:
        """获取本地屏幕分辨率"""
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
                    return (width, height)
        except Exception as e:
            logger.warning(f"[Workflow] 获取屏幕分辨率失败: {e}, 使用默认 1920x1080")
        return (1920, 1080)

    async def _capture_screenshot(self) -> str | None:
        """截取当前屏幕"""
        url = f"{LOCAL_ENGINE_URL}/execute_computer_use"
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(60.0, connect=10.0),
                trust_env=False,
            ) as client:
                resp = await client.post(url, json={"actions": [{"type": "screenshot"}]})
                resp.raise_for_status()
                data = resp.json()
                
            if isinstance(data, dict):
                results = data.get("results") or []
                for r in results:
                    if isinstance(r, dict) and r.get("ok"):
                        result = r.get("result") or {}
                        if isinstance(result, dict) and result.get("type") == "screenshot":
                            return result.get("image_base64")
        except Exception as e:
            logger.error(f"[Workflow] 截图失败: {e}")
        return None

    async def _execute_action(self, action: dict) -> dict | None:
        """执行单个动作"""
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
            logger.error(f"[Workflow] 执行动作失败: {e}")
            return None

    async def _run_agent(
        self,
        agent: Any,
        input_text: str,
        step: WorkflowStep,
        project: Optional[ProjectManager] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """运行 Agent"""
        # 检查是否是 CUAAgent，需要特殊处理
        if step.name == "CUAAgent":
            async for event in self._run_cua_agent(agent, input_text, step, project=project, **kwargs):
                yield event
        else:
            # 其他 Agent 不需要 interaction_manager 等特殊参数，过滤掉
            agent_kwargs = kwargs.copy()
            agent_kwargs.pop("interaction_manager", None)
            agent_kwargs.pop("session_id", None)
            agent_kwargs.pop("user_id", None)
            
            # 其他 Agent 直接调用 a_run
            async for event in agent.a_run(input_text, **agent_kwargs):
                yield event

    async def _run_cua_agent(
        self,
        agent: Any,
        input_text: str,
        step: WorkflowStep,
        project: Optional[ProjectManager] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        运行 CUA Agent（完整的循环执行逻辑）
        
        流程：截图 → AI推理 → 执行动作 → 再截图... 直到任务完成
        
        Args:
            project: 可选的 ProjectManager 实例，如果不提供则创建新的
        """
        import uuid
        interaction_manager: Optional[WorkflowInteractionManager] = kwargs.get("interaction_manager")
        
        # 获取屏幕分辨率
        if interaction_manager:
            # 远程模式：通过客户端获取逻辑分辨率
            req_id = str(uuid.uuid4())
            yield {
                "type": "client_action_request",
                "content": {
                    "action": "screen_info",
                    "request_id": req_id
                }
            }
            try:
                result_data = await interaction_manager.wait_for_result(req_id, timeout=30.0)
                if isinstance(result_data, dict) and result_data.get("status") != "error":
                    screen_width = result_data.get("width", 1920)
                    screen_height = result_data.get("height", 1080)
                    logger.info(f"[Workflow] 从客户端获取分辨率: {screen_width}x{screen_height}")
                else:
                    logger.warning(f"[Workflow] 客户端返回错误，使用默认分辨率")
                    screen_width, screen_height = 1920, 1080
            except Exception as e:
                logger.warning(f"[Workflow] 获取远程分辨率失败: {e}, 使用默认 1920x1080")
                screen_width, screen_height = 1920, 1080
        else:
            screen_width, screen_height = await self._get_screen_resolution()
        
        # 消息历史
        conversation_history = []
        
        # 使用传入的 ProjectManager 或创建新的
        if project is None:
            project = ProjectManager.create_new_task(
                workflow_id=kwargs.get("session_id"),
                user_id=kwargs.get("user_id"),
                name=f"CUA Task: {input_text[:50]}...",
            )
        task_id = project.task_id
        
        # 初始化 Step Logger（使用 ProjectManager）
        step_logger = CUAStepLogger(project_manager=project)
        step_logger.start_task()
        
        # 不再向前端发送技术元数据 (Task ID, Project Dir 等)，保持界面整洁
        # 这些信息已在 workflow_start 事件中作为结构化数据发送
        
        # 打印实际发给 AI 的完整指令 (作为上下文显示)
        yield {"type": "token", "content": f"**任务说明**:\n\n{input_text}\n\n"}
        
        for iteration in range(MAX_CUA_ITERATIONS):
            logger.info(f"[Workflow] CUA 第 {iteration + 1}/{MAX_CUA_ITERATIONS} 步")
            yield {"type": "token", "content": f"--- 第 {iteration + 1} 步 ---\n"}
            
            # 1. 截图获取当前屏幕状态
            screenshot = None
            if interaction_manager:
                req_id = str(uuid.uuid4())
                # 告诉客户端需要截图
                yield {
                    "type": "client_action_request",
                    "content": {
                        "action": "screenshot",
                        "request_id": req_id
                    }
                }
                try:
                    # 等待客户端上传截图结果
                    result_data = await interaction_manager.wait_for_result(req_id, timeout=60.0)
                    if isinstance(result_data, dict):
                        if result_data.get("status") == "error":
                            yield {"type": "error", "content": f"客户端截图失败: {result_data.get('error')}"}
                            break
                        screenshot = result_data.get("result") # base64 string
                    else:
                        screenshot = str(result_data)
                except asyncio.TimeoutError:
                    yield {"type": "error", "content": "等待客户端截图超时"}
                    break
                except Exception as e:
                    yield {"type": "error", "content": f"等待客户端截图出错: {e}"}
                    break
            else:
                screenshot = await self._capture_screenshot()
            
            if not screenshot:
                yield {"type": "error", "content": "无法获取屏幕截图"}
                break

            # 发送截图事件 (供前端结构化显示)
            yield {
                "type": "cua_step_start",
                "content": {
                    "step": iteration + 1,
                    "screenshot": screenshot,
                    "width": screen_width,
                    "height": screen_height
                }
            }

            # 2. 构建当前轮的输入
            current_images = [screenshot]
            
            if iteration == 0:
                current_message = input_text
            else:
                current_message = "请继续执行任务。如果任务已完成，请回复 'TASK_COMPLETED'。"
            
            reasoning_buffer = ""
            action_to_execute = None
            task_completed = False
            
            # 3. 调用 AI 进行推理
            # 准备参数：interaction_manager 不能传给 OpenAI
            agent_kwargs = kwargs.copy()
            agent_kwargs.pop("interaction_manager", None)
            
            async for event in agent.a_run(
                current_message,
                messages=conversation_history.copy(),
                images=current_images,
                display_width=screen_width,
                display_height=screen_height,
                environment="windows",
                task_id=task_id,
                project_manager=project,
                **agent_kwargs,
            ):
                event_type = event.get("type")
                
                if event_type == "reasoning_delta":
                    content = event.get("content", "")
                    if content:
                        yield {"type": "token", "content": content}
                        reasoning_buffer += content
                        
                        if "TASK_COMPLETED" in reasoning_buffer.upper():
                            task_completed = True
                
                elif event_type == "tool_call":
                    action = event.get("action")
                    if action:
                        action_to_execute = action
                
                elif event_type == "error":
                    yield {"type": "error", "content": event.get("content")}
            
            # 4. 检查任务是否完成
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
                        node_id=f"step_{iteration + 1}",
                        node_type="end",
                    )
                except Exception as e:
                    logger.warning(f"[Workflow] StepLogger error: {e}")
                
                yield {"type": "token", "content": "\n\n✅ CUA 任务已完成！\n"}
                break
            
            # 5. 如果没有动作，任务可能已完成
            if not action_to_execute:
                logger.info("[Workflow] 检测到没有动作，准备结束 CUA 循环")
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
                    logger.info("[Workflow] step_logger.log_step 完成")
                except Exception as e:
                    logger.warning(f"[Workflow] StepLogger error: {e}")
                
                logger.info("[Workflow] 准备 yield token (no action)")
                yield {"type": "token", "content": "\n\n✅ CUA 数据收集完成！\n"}
                logger.info("[Workflow] CUA Agent 循环结束 (no action)")
                break
            
            # 6. 执行动作
            mapped_action = {"type": action_to_execute.get("action_type")}
            for k, v in action_to_execute.items():
                if k != "action_type" and v is not None:
                    mapped_action[k] = v
            
            # 发送动作事件 (供前端标记坐标)
            yield {
                "type": "cua_step_action",
                "content": {
                    "step": iteration + 1,
                    "action": mapped_action
                }
            }

            action_desc = f"🖱️ 执行: {mapped_action.get('type')}"
            if mapped_action.get('type') == 'click':
                action_desc += f" @ ({mapped_action.get('x')}, {mapped_action.get('y')})"
            elif mapped_action.get('type') == 'type':
                text = mapped_action.get('text', '')
                action_desc += f" '{text[:30]}{'...' if len(text) > 30 else ''}'"
            elif mapped_action.get('type') == 'key':
                action_desc += f" [{mapped_action.get('key')}]"
            
            yield {"type": "token", "content": f"\n{action_desc}\n"}
            
            # 执行动作
            result = None
            if interaction_manager:
                req_id = str(uuid.uuid4())
                yield {
                    "type": "client_action_request",
                    "content": {
                        "action": "execute",
                        "request_id": req_id,
                        "params": mapped_action
                    }
                }
                try:
                    result_data = await interaction_manager.wait_for_result(req_id, timeout=60.0)
                    result = result_data
                except asyncio.TimeoutError:
                     logger.warning("[Workflow] 等待客户端执行动作超时")
                except Exception as e:
                     logger.error(f"[Workflow] 客户端动作执行出错: {e}")
            else:
                result = await self._execute_action(mapped_action)

            if result:
                logger.info(f"[Workflow] 动作执行结果: {result.get('status')}")
            
            # 7. 更新对话历史
            conversation_history.append({
                "role": "user",
                "content": current_message
            })
            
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
                    node_id=f"step_{iteration + 1}",
                    node_type="action",
                )
            except Exception as e:
                logger.warning(f"[Workflow] StepLogger error: {e}")
            
            # 9. 等待动作生效
            yield {"type": "token", "content": f"\n⏳ 等待 {ACTION_WAIT_TIME} 秒...\n\n"}
            await asyncio.sleep(ACTION_WAIT_TIME)
        
        else:
            yield {"type": "token", "content": f"\n\n⚠️ 已达到最大迭代次数 ({MAX_CUA_ITERATIONS})，任务可能未完成。\n"}
    
    async def _run_node(
        self,
        node: Any,
        input_text: str,
        step: WorkflowStep,
        project: Optional[ProjectManager] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """运行 Node"""
        # 获取 node 保存的 run 参数（如 expand_query, include_images）
        run_params = getattr(node, '_run_params', {})
        
        # RAGNode.run() 只接受特定参数，过滤掉不支持的参数
        if step.name == "RAGNode":
            # RAGNode.run() 支持的参数：model, expand_query, include_images, project
            # 注意：task_id 不从配置读取，始终从 project 获取
            allowed_params = {'model', 'expand_query', 'include_images'}  # 移除 task_id
            filtered_params = {k: v for k, v in run_params.items() if k in allowed_params}
            
            # task_id 始终从 project 获取，不受配置影响
            if project is not None:
                filtered_params['task_id'] = project.task_id
                filtered_params['project'] = project
                logger.info(f"[Workflow] RAGNode 使用 project.task_id: {project.task_id}")
            else:
                # 没有 project 时才从其他来源获取
                if kwargs.get('task_id'):
                    filtered_params['task_id'] = kwargs['task_id']
                else:
                    import uuid
                    filtered_params['task_id'] = str(uuid.uuid4())
                    logger.warning(f"[Workflow] RAGNode 无 project，使用生成的 task_id: {filtered_params['task_id']}")
            
            async for event in node.run(input_text, **filtered_params):
                yield event
        elif step.name == "ExportNode":
            # ExportNode.run() 支持的参数：filename, project
            allowed_params = {'filename'}
            filtered_params = {k: v for k, v in run_params.items() if k in allowed_params}
            
            # 传递 project
            if project is not None:
                filtered_params['project'] = project
                logger.info(f"[Workflow] ExportNode 输出到 project: {project.task_id}/outputs/")
            
            async for event in node.run(input_text, **filtered_params):
                yield event
        else:
            # 其他 Node 尝试合并所有参数
            merged_kwargs = {**run_params, **kwargs}
            
            # 通用：如果有 project 参数，尝试传递
            if project is not None and 'project' not in merged_kwargs:
                merged_kwargs['project'] = project
            
            if hasattr(node, "run"):
                async for event in node.run(input_text, **merged_kwargs):
                    yield event
            elif hasattr(node, "a_run"):
                async for event in node.a_run(input_text, **merged_kwargs):
                    yield event
            else:
                raise ValueError(f"Node {step.name} 没有 run 或 a_run 方法")
    
    async def execute(
        self,
        workflow: WorkflowConfig,
        user_input: str,
        project: Optional[ProjectManager] = None,
        use_ai_run_cua: bool = False,
        ai_run_url: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        执行工作流
        
        Args:
            workflow: 工作流配置
            user_input: 用户输入
            project: 可选的 ProjectManager 实例
            **kwargs: 额外的参数（如 session_id, user_id 等）
        
        Yields:
            执行过程中的事件
        """
        # 如果没有传入 project，创建一个新的
        if project is None:
            project = ProjectManager.create_new_task(
                workflow_id=kwargs.get("session_id"),
                user_id=kwargs.get("user_id"),
                name=f"Workflow: {workflow.name}",
                description=workflow.description,
            )
        
        # logger.info(f"[Workflow] 开始执行工作流: {workflow.name}, task_id: {project.task_id}")
        
        # 发送工作流开始事件，包含项目信息
        yield {
            "type": "workflow_start",
            "content": {
                "name": workflow.name,
                "description": workflow.description,
                "total_steps": len([s for s in workflow.steps if s.enabled]),
                "task_id": project.task_id,
                "project_dir": project.root_dir,
            }
        }
        
        # 存储各步骤的结果
        step_results: Dict[str, Any] = {}
        
        # 依次执行每个步骤
        enabled_steps = [s for s in workflow.steps if s.enabled]
        for i, step in enumerate(enabled_steps):
            logger.info(f"[Workflow] 执行步骤 {i+1}/{len(enabled_steps)}: {step.id} ({step.name})")
            
            yield {
                "type": "step_start",
                "content": {
                    "step_id": step.id,
                    "step_index": i + 1,
                    "total_steps": len(enabled_steps),
                    "step_name": step.name,
                    "step_type": step.type.value,
                    "description": step.description,
                }
            }
            
            try:
                # 创建组件
                component = self._create_component(step, use_ai_run_cua, ai_run_url)
                
                # 解析输入
                resolved_input = self._resolve_input(step, user_input, step_results)
                
                # 收集步骤输出
                step_output_tokens: List[str] = []
                step_output_data: Dict[str, Any] = {}
                markdown_report_content: Optional[str] = None  # 用于存储提取的 markdown 报告
                
                # 运行组件
                if step.type == StepType.AGENT:
                    async for event in self._run_agent(component, resolved_input, step, project=project, **kwargs):
                        # 转发事件，添加步骤信息
                        event["step_id"] = step.id
                        yield event
                        
                        # 收集输出
                        if event.get("type") == "token":
                            step_output_tokens.append(event.get("content", ""))
                        elif event.get("type") == "markdown_report":
                            # 优先保存提取的 markdown 报告内容
                            markdown_report_content = event.get("content", "")
                        elif event.get("type") not in ["status"]:
                            step_output_data.update(event)
                else:
                    async for event in self._run_node(component, resolved_input, step, project=project, **kwargs):
                        # 转发事件，添加步骤信息
                        event["step_id"] = step.id
                        yield event
                        
                        # 收集输出
                        if event.get("type") == "token":
                            step_output_tokens.append(event.get("content", ""))
                        elif event.get("type") == "markdown_report":
                            # 优先保存提取的 markdown 报告内容
                            markdown_report_content = event.get("content", "")
                        elif event.get("type") not in ["status"]:
                            step_output_data.update(event)
                
                # 保存步骤结果
                # 如果有提取的 markdown 报告，优先使用；否则使用完整的 token 输出
                output_key = step.output_key or step.id
                final_text = markdown_report_content if markdown_report_content else "".join(step_output_tokens)
                result_obj = {
                    "text": final_text,
                    "data": step_output_data,
                    "step_id": step.id,     # 保存 ID
                    "output_key": output_key # 保存 Output Key
                }
                
                # 双重索引：既可以通过 output_key 找到，也可以通过 step_id 找到
                step_results[output_key] = result_obj
                step_results[step.id] = result_obj
                
                yield {
                    "type": "step_complete",
                    "content": {
                        "step_id": step.id,
                        "step_index": i + 1,
                        "output_key": output_key,
                    }
                }
                
            except Exception as e:
                logger.error(f"[Workflow] 步骤 {step.id} 执行失败: {e}")
                yield {
                    "type": "step_error",
                    "content": {
                        "step_id": step.id,
                        "error": str(e),
                    }
                }
                # 根据配置决定是否继续执行后续步骤
                # 这里默认停止执行
                yield {
                    "type": "workflow_error",
                    "content": {
                        "error": f"步骤 {step.id} 执行失败: {e}",
                    }
                }
                return
        
        logger.info(f"[Workflow] 工作流执行完成: {workflow.name}")
        yield {
            "type": "workflow_complete",
            "content": {
                "name": workflow.name,
                "results": {k: v.get("text", "")[:200] for k, v in step_results.items()},  # 截断预览
            }
        }
    
    async def execute_from_json(
        self,
        workflow_json: str,
        user_input: str,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        从 JSON 字符串执行工作流
        
        Args:
            workflow_json: 工作流 JSON 配置
            user_input: 用户输入
            **kwargs: 额外参数
        
        Yields:
            执行过程中的事件
        """
        workflow = WorkflowConfig.from_json(workflow_json)
        async for event in self.execute(workflow, user_input, **kwargs):
            yield event


