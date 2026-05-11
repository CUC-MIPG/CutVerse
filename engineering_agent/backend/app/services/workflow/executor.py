"""
AI_Run Workflow Executor - 核心调度器

架构说明：
- Backend 通过 SSE 发送 client_request 事件给 Frontend
- Frontend 转发请求给 Local Engine（客户端本地）
- Local Engine 执行后，Frontend 通过 /workflow/callback 回传结果
- Backend 通过 WorkflowInteractionManager 等待并获取结果

设计原则:
- 单次调用，单次返回: AI_Run 每次调用处理一个节点
- 节点类型分发: 根据节点类型采用不同的处理策略
- 自动化循环: 根据节点结果决定是否自动继续或等待前端操作
"""
import asyncio
import logging
import time
import datetime
from typing import Any, AsyncGenerator, Dict, Optional

from .ai_run_client import AIRunClient, CUAEventConverter
from .interaction_manager import WorkflowInteractionManager
from .exceptions import ScreenshotAcquisitionError, AIRunServiceError, InfiniteLoopError, InsufficientCreditsError

from .constants import (
    DEFAULT_AI_RUN_URL,
    DEFAULT_WORKFLOW_ID,
    MAX_ITERATIONS,
    MAX_SCREENSHOT_ATTEMPTS,
    SCREENSHOT_RETRY_DELAY,
    TOOL_CALL_TIMEOUT,
    WORKFLOW_DEBUG,
)

from .handlers import ScreenshotHandler, ToolCallHandler, ActionExecutor, CUARequestHandler
from .utils import LoopDetector, log_message, normalize_action_for_local_engine
from .credits import calculate_credits_from_step, deduct_credits, get_balance

logger = logging.getLogger(__name__)


class AIRunWorkflowExecutor:
    """
    AI_Run 工作流执行器 - 支持自动化循环
    
    节点处理策略:
    - GUI节点: 返回Action → 通过SSE请求前端执行 → 等待回调 → 自动继续
    - 其他节点: 返回结果 → 立即自动继续
    
    架构:
    - Backend (Server) <--SSE--> Frontend (Browser) <--HTTP--> Local Engine (Client PC)
    """
    
    def __init__(self, ai_run_url: str = None):
        self.ai_run_url = ai_run_url or DEFAULT_AI_RUN_URL
        self.ai_run_client = AIRunClient(base_url=self.ai_run_url)
        self.event_converter = CUAEventConverter()
        
        # Handlers
        self.screenshot_handler = ScreenshotHandler()
        self.tool_call_handler = ToolCallHandler(self.screenshot_handler)
        self.action_executor = ActionExecutor(self.screenshot_handler)
        self.cua_handler = CUARequestHandler(self.ai_run_url)
        
        # 工作流标识
        self.workflow_id = None  # 不使用 DEFAULT_WORKFLOW_ID，允许为 None
        self.workflow_run_id = None
        
        # 工作流循环控制
        self.max_iterations = MAX_ITERATIONS
        self.current_iteration = 0
        self.workflow_completed = False
        self.current_screenshot_base64 = None
        
        # 屏幕信息缓存
        self._screen_width: Optional[int] = None
        self._screen_height: Optional[int] = None
        
        # 项目文件列表缓存（用于 AI 上下文）
        self._current_project_files: Optional[str] = None
        
        # 无限循环检测器
        self.loop_detector = LoopDetector()

        # 交互管理器引用
        self._interaction_manager: Optional[WorkflowInteractionManager] = None

        # 待传递给 AI_Run 的执行结果
        self._pending_execution_result: Optional[Dict[str, Any]] = None

        # Token usage 累计数据（每次收到的都是总量）
        self._last_token_usage: Optional[Dict[str, Any]] = None

        # 积分耗尽标记（balance < -1000 时触发，下一次迭代前停止）
        self._credits_exhausted: bool = False

    async def execute(
        self,
        workflow_id: str,
        user_input: str,
        workflow_run_id: Optional[str] = None,
        user_id: Optional[str] = None,
        interaction_manager: Optional[WorkflowInteractionManager] = None,
        chat_id: Optional[str] = None,
        project_id: Optional[str] = None,
        attached_files: Optional[list] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        执行工作流 - 主入口
        
        Args:
            workflow_id: 工作流ID
            user_input: 用户输入
            workflow_run_id: 工作流执行实例ID
            user_id: 用户 ID
            interaction_manager: 交互管理器（SSE 模式必需）
            chat_id: 聊天会话ID
            project_id: 项目ID
            attached_files: 附加的文件/文件夹列表
            
        Yields:
            执行过程中的事件
        """
        # 保存上下文
        # 注意：workflow_id 可以为 None，不使用 DEFAULT_WORKFLOW_ID 作为默认值
        self.workflow_id = workflow_id  # 允许为 None
        self.workflow_run_id = workflow_run_id
        self._user_id = user_id  # 用于积分扣费
        self._user_input = user_input  # 用于积分交易描述
        self._interaction_manager = interaction_manager
        self._attached_files = attached_files  # 保存附加文件
        self._attached_images = kwargs.get("attached_images")  # 保存附加图片（base64）
        self._user_api_keys = kwargs.get('user_api_keys') or {}
        
        context = {
            "workflow_id": self.workflow_id,  # 可以为 None
            "workflow_run_id": workflow_run_id,
            "user_id": user_id,
            "chat_id": chat_id,
            "project_id": project_id,
        }
        
        # 性能监测
        perf_start = time.time()
        logger.info(f"[Executor] ===== Execute 开始 ===== workflow_id={self.workflow_id or 'None'}")

        if not interaction_manager:
            logger.warning("[Executor] interaction_manager 未提供，SSE 回调模式可能无法正常工作")

        try:
            # 1. 重置状态
            self._reset_state()

            # 1.5 积分预检：balance < 0 则拒绝启动
            if user_id and user_id != "anonymous":
                try:
                    balance = get_balance(user_id)
                    print(f"[CREDITS] 🔍 启动前余额检查: user={user_id[:8]}..., balance={balance}")
                    if balance < 0:
                        raise InsufficientCreditsError(
                            message=f"积分不足（当前余额: {balance}），请充值后再试",
                            credits_balance=balance,
                        )
                except InsufficientCreditsError:
                    raise
                except Exception as e:
                    # 查询失败不阻塞工作流
                    print(f"[CREDITS] ⚠️  余额查询失败，继续执行: {e}")

            # 2. 发送开始事件
            yield self._create_start_event(context)
            
            # 3. 获取初始截图
            async for event in self._acquire_initial_screenshot(interaction_manager):
                yield event
            
            # 4. 检查 AI_Run 服务健康状态
            if not await self._check_ai_run_health():
                raise AIRunServiceError("AI_Run服务不可用")
            
            # 5. 主循环
            async for event in self._main_loop(user_input, interaction_manager, context):
                yield event
            
            # 6. 完成处理
            async for event in self._finalize():
                yield event

        except InsufficientCreditsError as e:
            print(f"[CREDITS] 🚫 积分不足，工作流未启动: balance={e.credits_balance}")
            yield {
                **self._create_error_event(e, context),
                "credits_balance": e.credits_balance,
            }
        except ScreenshotAcquisitionError as e:
            yield self._create_error_event(e, context)
        except InfiniteLoopError as e:
            yield self._create_error_event(e, context)
        except AIRunServiceError as e:
            yield self._create_error_event(e, context)
        except Exception as e:
            logger.error(f"[Executor] 工作流执行失败: {e}", exc_info=True)
            yield {
                "type": "error",
                "content": f"AI_Run 工作流执行失败: {str(e)}",
                "error_code": "UNKNOWN_ERROR",
                "recoverable": False,
                **context,
            }

    def _reset_state(self) -> None:
        """重置执行器状态"""
        self.current_iteration = 0
        self.workflow_completed = False
        self.current_screenshot_base64 = None
        self._screen_width = None
        self._screen_height = None
        self._current_project_files = None
        self._pending_execution_result = None
        self._last_token_usage = None
        self._credits_exhausted = False
        self.loop_detector.reset()
        logger.info("[Executor] 状态已重置")

    def _create_start_event(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """创建开始事件"""
        return {
            "type": "workflow_start",
            "content": f"开始执行工作流: {self.workflow_id}",
            "workflow_name": self.workflow_id,
            **context,
        }

    def _create_error_event(self, error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
        """创建错误事件"""
        return {
            "type": "error",
            "content": str(error),
            "error_code": getattr(error, 'error_code', 'UNKNOWN_ERROR'),
            "recoverable": getattr(error, 'recoverable', False),
            "workflow_name": self.workflow_id,
            **context,
        }

    async def _acquire_initial_screenshot(
        self,
        interaction_manager: Optional[WorkflowInteractionManager],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        获取初始截图（带重试）
        """
        perf_start = time.time()
        logger.info("[Executor] 开始获取初始截图")
        
        screenshot_base64: Optional[str] = None
        screen_w: Optional[int] = None
        screen_h: Optional[int] = None
        
        for attempt in range(MAX_SCREENSHOT_ATTEMPTS):
            try:
                async for event in self.screenshot_handler.request_via_sse(interaction_manager):
                    if event.get("type") == "_internal_screenshot_result":
                        screen_w = event.get("screen_width")
                        screen_h = event.get("screen_height")
                        screenshot_base64 = event.get("screenshot_base64")
                        # 提取项目文件列表
                        project_files = event.get("project_files")
                        if project_files:
                            self._current_project_files = project_files
                            logger.info(f"[Executor] 📁 获取到项目文件列表，长度={len(project_files)}")
                    else:
                        yield event

                if self.screenshot_handler.validate(screenshot_base64):
                    self._screen_width = screen_w
                    self._screen_height = screen_h
                    self.current_screenshot_base64 = screenshot_base64
                    break

                logger.warning(f"[Executor] 截图验证失败，尝试 {attempt + 1}/{MAX_SCREENSHOT_ATTEMPTS}")
                
            except Exception as e:
                logger.error(f"[Executor] 截图获取异常 ({attempt + 1}/{MAX_SCREENSHOT_ATTEMPTS}): {e}")

            if attempt < MAX_SCREENSHOT_ATTEMPTS - 1:
                await asyncio.sleep(SCREENSHOT_RETRY_DELAY)

        # 检查是否获取到 screen_info（必需）
        if not (self._screen_width and self._screen_height):
            raise ScreenshotAcquisitionError(
                f"经过 {MAX_SCREENSHOT_ATTEMPTS} 次尝试，无法获取有效的 screen_info"
            )

        # 截图是可选的
        if not screenshot_base64:
            self.current_screenshot_base64 = None
            logger.info("[Executor] ℹ️ 初始截图为空，后续调用将不包含截图")
        
        perf_duration = time.time() - perf_start
        logger.info(f"[Executor] ✅ 初始截图获取完成 [耗时: {perf_duration:.3f}s]")
        
        if WORKFLOW_DEBUG and screen_w and screen_h:
            yield {"type": "token", "content": f"\n[debug] screen_info: {screen_w}x{screen_h}\n"}
        
        yield {"type": "screenshot_received", "content": "已获取并验证初始截图"}

    async def _main_loop(
        self,
        user_input: str,
        interaction_manager: Optional[WorkflowInteractionManager],
        context: Dict[str, Any],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        主执行循环
        """
        logger.info("[Executor] ===== 开始主循环 =====")
        
        while not self.workflow_completed and self.current_iteration < self.max_iterations:
            # 积分耗尽检查（上一步扣费后 balance < -1000）
            if self._credits_exhausted:
                print(f"[CREDITS] 🚫 积分已耗尽，停止工作流")
                yield {
                    "type": "error",
                    "content": "积分已耗尽，工作流已停止。请充值后再试。",
                    "error_code": "CREDITS_EXHAUSTED",
                    "recoverable": False,
                    **context,
                }
                break

            self.current_iteration += 1
            logger.info(f"[Executor] ----- 迭代 #{self.current_iteration} -----")

            # 确保有有效截图
            async for event in self._ensure_valid_screenshot(interaction_manager):
                yield event

            # 处理一次 AI_Run 调用
            async for event in self._process_one_iteration(
                user_input, interaction_manager, context
            ):
                yield event

    async def _ensure_valid_screenshot(
        self,
        interaction_manager: Optional[WorkflowInteractionManager],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """确保当前有有效截图"""
        if self.screenshot_handler.validate(self.current_screenshot_base64):
            return
        
        logger.info("[Executor] 需要获取截图（当前截图为空或无效）")
        
        for attempt in range(MAX_SCREENSHOT_ATTEMPTS):
            try:
                async for event in self.action_executor.execute_via_sse(
                    [{"type": "screenshot"}],
                    interaction_manager
                ):
                    if event.get("type") == "_internal_action_result":
                        new_screenshot = event.get("screenshot_base64")
                        if self.screenshot_handler.validate(new_screenshot):
                            self.current_screenshot_base64 = new_screenshot
                            logger.info("[Executor] ✅ 截图获取成功")
                            return
                    else:
                        yield event

                logger.warning(f"[Executor] 截图获取失败 ({attempt + 1}/{MAX_SCREENSHOT_ATTEMPTS})")
                
            except Exception as e:
                logger.error(f"[Executor] 截图获取异常 ({attempt + 1}/{MAX_SCREENSHOT_ATTEMPTS}): {e}")

            if attempt < MAX_SCREENSHOT_ATTEMPTS - 1:
                await asyncio.sleep(SCREENSHOT_RETRY_DELAY)

        raise ScreenshotAcquisitionError(
            f"经过 {MAX_SCREENSHOT_ATTEMPTS} 次尝试，无法获取有效截图"
        )

    async def _process_one_iteration(
        self,
        user_input: str,
        interaction_manager: Optional[WorkflowInteractionManager],
        context: Dict[str, Any],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理单次 AI_Run 调用迭代
        """
        perf_start = time.time()
        logger.info(f"[Executor] 🔹 开始第 {self.current_iteration} 次 AI_Run 调用")

        pending_action: Optional[Dict[str, Any]] = None
        perf_first_event_received = False

        # 构建 additional_context（包含项目文件列表等）
        additional_context = None
        if self._current_project_files:
            additional_context = f"## Project Files\n{self._current_project_files}"
            logger.info(f"[Executor] 📁 附带项目文件列表，长度={len(self._current_project_files)}")

        async with self.ai_run_client:
            async for ai_run_event in self.ai_run_client.stream_computer_use_action(
                instruction=user_input,
                screenshot_base64=self.current_screenshot_base64,
                additional_context=additional_context,
                uia_data={
                    "screen_width": self._screen_width,
                    "screen_height": self._screen_height,
                },
                task_id=context.get("workflow_run_id") or self.workflow_run_id,
                workflow_id=self.workflow_id,
                user_id=context.get("user_id"),
                project_id=context.get("project_id"),
                chat_id=context.get("chat_id"),
                execution_result=self._pending_execution_result,
                attached_files=self._attached_files,
                attached_images=self._attached_images,
                user_api_keys=self._user_api_keys if self._user_api_keys else None,
            ):
                # 性能监测：第一个事件
                if not perf_first_event_received:
                    perf_latency = time.time() - perf_start
                    logger.info(f"[Executor] ⚡ 首个事件 [延迟: {perf_latency:.3f}s]")
                    perf_first_event_received = True

                # 清空执行结果（已传递）
                if self._pending_execution_result:
                    self._pending_execution_result = None

                # 转换事件格式
                event = self.event_converter.convert_to_engineering_format(ai_run_event)
                event["workflow_name"] = self.workflow_id
                event["workflow_run_id"] = context.get("workflow_run_id")
                
                # 消息落盘
                log_message("RECV", event, context=f"iteration={self.current_iteration}")

                evt_type = event.get("type", "unknown")

                # 捕获内部 token usage 事件（不传给前端），逐 step 扣费
                if evt_type == "_internal_step_token_usage":
                    step_usage = ai_run_event.get("step_token_usage") or {}
                    self._last_token_usage = step_usage
                    cs = step_usage.get("current_step") or {}
                    print(f"[CREDITS] 💰 收到 step token_usage: step#{cs.get('step_number','?')}, step_tokens={cs.get('total_tokens', 0)}, workflow_total={step_usage.get('total_tokens', 0)}")
                    self._deduct_step_credits(step_usage)
                    continue

                # 处理 workflow_complete/workflow_completed
                if evt_type in ("workflow_complete", "workflow_completed"):
                    self.workflow_completed = True
                    logger.info(f"[Executor] ✅✅✅ 收到 {evt_type} 事件 ✅✅✅")
                    yield event
                    return

                # 处理 node_complete 中的完成标志
                if evt_type in ("node_complete", "node_end"):
                    if self._check_node_complete_for_workflow_end(event):
                        self.workflow_completed = True
                        yield event
                        continue
                    
                    # 如果有 pending tool_call，在 node_complete 时 break
                    if pending_action and pending_action.get("type") == "_tool_call":
                        logger.info("[Executor] node_complete 收到，有 pending tool_call，break")
                        yield event
                        break

                # 处理 cua_request（异步，不阻塞）
                if evt_type == "cua_request":
                    asyncio.create_task(
                        self.cua_handler.handle(event, interaction_manager)
                    )
                    yield event
                    continue

                yield event

                # 处理 tool_call
                if evt_type == "tool_call":
                    pending_action = self._handle_tool_call_event(event)
                    if pending_action and pending_action.get("type") == "_stop_and_refresh":
                        continue

                # 处理 cua_end
                if evt_type == "cua_end":
                    if pending_action:
                        logger.info(f"[Executor] cua_end，pending_action: {pending_action.get('type')}")
                        break
                    continue

                # 处理 cua_update 中的完成信号
                if evt_type == "cua_update":
                    result = self._check_cua_update_for_completion(event)
                    if result == "finish":
                        self.workflow_completed = True
                        continue
                    elif result == "stop":
                        pending_action = {"type": "_stop_and_refresh"}
                        continue

        # 处理 pending_action
        if pending_action:
            async for event in self._handle_pending_action(
                pending_action, interaction_manager
            ):
                yield event

    def _check_node_complete_for_workflow_end(self, event: Dict[str, Any]) -> bool:
        """检查 node_complete 事件中是否包含工作流完成标志"""
        content = event.get("content") or event.get("result", {})
        if content.get("is_workflow_completed"):
            logger.info("[Executor] 通过 node_complete.is_workflow_completed 检测到工作流完成")
            return True
        
        action_data = content.get("action", {})
        if isinstance(action_data, dict):
            action_type = action_data.get("type") or action_data.get("action")
            if isinstance(action_type, str) and action_type.lower() in ("finish_milestone", "stop"):
                logger.info(f"[Executor] 检测到 {action_type} action，标记完成")
                return True
        return False

    def _handle_tool_call_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """处理 tool_call 事件，返回 pending_action"""
        parsed = self.tool_call_handler.parse_tool_call(event)
        if not parsed:
            return None
        
        tool_call_id = parsed["tool_call_id"]
        target = parsed["target"]
        name = parsed["name"]
        
        logger.info(f"[Executor] 收到 tool_call: id={tool_call_id}, target={target}, name={name}")
        
        # stop 动作不需要执行
        if name == "stop":
            logger.info("[Executor] 收到 stop action")
            return {"type": "_stop_and_refresh"}
        
        return {
            "type": "_tool_call",
            "tool_call_id": tool_call_id,
            "target": target,
            "name": name,
        }

    def _check_cua_update_for_completion(self, event: Dict[str, Any]) -> Optional[str]:
        """检查 cua_update 中是否有完成信号"""
        content = event.get("content") or {}
        if isinstance(content, dict):
            act_name = content.get("type", "")
            if isinstance(act_name, str):
                if act_name.upper() == "FINISH_MILESTONE":
                    logger.info("[Executor] ✅✅✅ 收到 FINISH_MILESTONE ✅✅✅")
                    return "finish"
                if act_name.upper() == "STOP":
                    logger.info("[Executor] 收到 stop action")
                    return "stop"
        return None

    async def _handle_pending_action(
        self,
        pending_action: Dict[str, Any],
        interaction_manager: Optional[WorkflowInteractionManager],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """处理待执行的动作"""
        action_type = pending_action.get("type", "unknown")
        
        # stop 后只获取截图
        if action_type == "_stop_and_refresh":
            logger.info("[Executor] 节点完成（stop），获取新截图")
            async for event in self.action_executor.execute_via_sse(
                [{"type": "screenshot"}],
                interaction_manager
            ):
                if event.get("type") == "_internal_action_result":
                    new_screenshot = event.get("screenshot_base64")
                    if new_screenshot:
                        self.current_screenshot_base64 = new_screenshot
                        logger.info("[Executor] 📸 截图更新成功")
                else:
                    yield event
            return
        
        # tool_call：等待回调
        if action_type == "_tool_call":
            async for event in self._handle_tool_call(pending_action, interaction_manager):
                yield event
            return
        
        # 旧格式：通过 client_request 执行
        logger.info(f"[Executor] 执行动作（旧格式）: {action_type}")
        
        yield {
            "type": "action_pending",
            "content": {"action": pending_action, "message": f"请求执行: {action_type}"}
        }
        
        # 执行动作 + wait + screenshot
        new_screenshot: Optional[str] = None
        async for event in self.action_executor.execute_via_sse(
            [pending_action, {"type": "wait", "seconds": 0.8}, {"type": "screenshot"}],
            interaction_manager
        ):
            if event.get("type") == "_internal_action_result":
                new_screenshot = event.get("screenshot_base64")
            else:
                yield event

        if new_screenshot:
            self.current_screenshot_base64 = new_screenshot
            yield {
                "type": "action_completed",
                "content": {
                    "action": pending_action,
                    "message": f"Action执行完成: {action_type}",
                    "screenshot_updated": True,
                },
                # 如果有新截图，包含在事件中供 Web 端显示
                "screenshot": new_screenshot,
            }
        else:
            logger.warning("[Executor] ❌ 动作执行后未获取到截图")
            yield {
                "type": "action_failed",
                "content": {"action": pending_action, "message": "⚠️ 未获取到截图"},
            }

    async def _handle_tool_call(
        self,
        pending_action: Dict[str, Any],
        interaction_manager: Optional[WorkflowInteractionManager],
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """处理 tool_call 动作"""
        tool_call_id = pending_action["tool_call_id"]
        target = pending_action["target"]
        name = pending_action["name"]
        
        logger.info(f"[Executor] 等待 tool_call 回调: id={tool_call_id}")
        
        if not interaction_manager:
            logger.warning("[Executor] interaction_manager 未提供，无法等待回调")
            return
        
        result = await self.tool_call_handler.wait_for_callback(
            tool_call_id, target, name, interaction_manager, timeout=TOOL_CALL_TIMEOUT
        )
        
        if result["success"]:
            # 保存执行结果，下次 AI_Run 调用时传递
            self._pending_execution_result = result["result"]
            logger.info(f"[Executor] 保存执行结果: keys={list(result['result'].keys()) if isinstance(result['result'], dict) else 'N/A'}")
            
            # 更新截图
            if result["screenshot"]:
                self.current_screenshot_base64 = result["screenshot"]
                logger.info("[Executor] 📸 tool_call 回调包含截图")
            
            # 更新项目文件列表
            if result.get("project_files"):
                self._current_project_files = result["project_files"]
                logger.info(f"[Executor] 📁 tool_call 回调包含项目文件列表，长度={len(result['project_files'])}")
            else:
                # 没有截图，主动请求
                async for event in self.action_executor.execute_via_sse(
                    [{"type": "screenshot"}],
                    interaction_manager
                ):
                    if event.get("type") == "_internal_action_result":
                        new_screenshot = event.get("screenshot_base64")
                        if new_screenshot:
                            self.current_screenshot_base64 = new_screenshot
                    else:
                        yield event
            
            yield {
                "type": "action_completed",
                "content": {
                    "tool_call_id": tool_call_id,
                    "target": target,
                    "name": name,
                    "message": "tool_call 执行完成",
                    "screenshot_updated": result["screenshot"] is not None,
                },
                # 如果有新截图，包含在事件中供 Web 端显示
                "screenshot": self.current_screenshot_base64,
            }
        else:
            error_msg = result["error"] or "未知错误"
            yield {
                "type": "action_failed",
                "content": {
                    "tool_call_id": tool_call_id,
                    "message": f"tool_call 执行失败: {error_msg}",
                },
            }

    async def _finalize(self) -> AsyncGenerator[Dict[str, Any], None]:
        """完成处理"""
        logger.info(f"[Executor] ===== 主循环结束 =====")
        logger.info(f"[Executor] completed={self.workflow_completed}, iterations={self.current_iteration}/{self.max_iterations}")

        if self.workflow_completed:
            logger.info(f"[Executor] ✅ 工作流完成，共执行 {self.current_iteration} 步")
            if WORKFLOW_DEBUG:
                yield {"type": "token", "content": f"\n[debug] ✅ 完成，共 {self.current_iteration} 步\n"}
        else:
            logger.warning(f"[Executor] ⚠️ 达到最大迭代次数限制")
            yield {"type": "warning", "content": f"达到最大迭代次数限制 ({self.current_iteration})"}

    def _deduct_step_credits(self, step_token_usage: dict) -> None:
        """根据 current_step 增量数据扣除本 step 的积分"""
        user_id = self._user_id
        if not user_id:
            print(f"[CREDITS] ⏭️  无 user_id，跳过扣费")
            return

        try:
            amount = calculate_credits_from_step(step_token_usage)
            if amount <= 0:
                return

            current_step = step_token_usage.get("current_step") or {}
            step_number = current_step.get("step_number", "?")
            # 截取 instruction 前 50 字符
            instruction = (self._user_input or "")[:50]
            description = f"Run [{instruction}] Step #{step_number}"
            print(f"[CREDITS] 💰 开始扣费: user={user_id[:8]}..., amount={amount}, workflow_run={self.workflow_run_id}")
            new_balance = deduct_credits(
                user_id=user_id,
                amount=amount,
                description=description,
                reference_id=self.workflow_run_id,
            )

            # 扣费后余额 < -1000 → 标记耗尽，下一次迭代前停止
            if new_balance is not None and new_balance < -1000:
                print(f"[CREDITS] 🚫 余额低于阈值: balance={new_balance} < -1000，标记耗尽")
                self._credits_exhausted = True
        except Exception as e:
            print(f"[CREDITS] ❌ Step 扣费失败: {e}")
            logger.error(f"[Executor] Step 扣费失败（不影响工作流）: {e}", exc_info=True)

    async def _check_ai_run_health(self) -> bool:
        """检查 AI_Run 服务健康状态"""
        try:
            health_ok = await self.ai_run_client.health_check()
            if health_ok:
                logger.info("[Executor] AI_Run 服务健康检查通过")
            else:
                logger.warning("[Executor] AI_Run 服务健康检查失败")
            return health_ok
        except Exception as e:
            logger.error(f"[Executor] AI_Run 服务健康检查异常: {e}")
            return False

    async def close(self):
        """关闭执行器"""
        if hasattr(self, 'ai_run_client'):
            await self.ai_run_client.close()


# 兼容性封装
class WorkflowExecutor(AIRunWorkflowExecutor):
    """兼容性封装，继承 AI_Run 执行器"""
    
    def __init__(self, ai_run_url: str = None):
        super().__init__(ai_run_url)
        logger.info("[Workflow] 使用 AI_Run 执行器")
    
    async def execute(
        self,
        workflow_id: str,
        user_input: str,
        use_ai_run_cua: bool = True,  # 已忽略
        ai_run_url: Optional[str] = None,  
        workflow_run_id: Optional[str] = None,
        user_id: Optional[str] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """兼容原有接口"""
        if ai_run_url and ai_run_url != self.ai_run_url:
            self.ai_run_url = ai_run_url
            self.ai_run_client = AIRunClient(base_url=self.ai_run_url)
            self.cua_handler = CUARequestHandler(self.ai_run_url)
            logger.info(f"[Workflow] 更新 AI_Run URL: {ai_run_url}")
        
        async for event in super().execute(
            workflow_id=workflow_id,
            user_input=user_input,
            workflow_run_id=workflow_run_id,
            user_id=user_id,
            **kwargs
        ):
            yield event
