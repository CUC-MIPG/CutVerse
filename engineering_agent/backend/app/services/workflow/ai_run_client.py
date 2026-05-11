"""
AIRunClient - AI_Run服务客户端
"""

import asyncio
import aiohttp
import json
import time
import datetime
import uuid
from typing import AsyncGenerator, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class AIRunClient:
    """AI_Run服务HTTP客户端"""

    # ===== 事件过滤：前端可见事件类型（根据 message-schema-v4.md）=====
    FRONTEND_VISIBLE_EVENTS = {
        "text",
        "client_request",
        "tool_call",           # GUI/Office 动作执行请求（新标准格式）
        "cua_start",
        "cua_delta",
        "cua_update",
        "cua_request",  # 暂未实现，但预留
        "cua_end",
        "error",
        "workflow_completed",  # 工作流完成事件（AI Run 发送）
        "workflow_complete",   # 工作流完成事件（转换后）
        "workflow_progress",   # 工作流进度事件（节点切换通知）
        "node_start",          # 节点开始事件
        "node_end",            # 节点结束事件
        "node_complete",       # 节点完成事件（会被转换为 node_end）
    }

    # ===== 事件过滤：内部事件类型（不转发给前端）=====
    INTERNAL_EVENTS = {
        "config_info",
        "status",
        "metadata",
        "final_result",
        "planner_complete",
        "actor_complete",
        "flow_control_complete",
        "functional_complete",
        "mcp_complete",
        "tool_complete",
        "done",  # 流结束标记在 executor 层处理
    }

    def __init__(self, base_url: str = "http://localhost:8326"):
        self.base_url = base_url.rstrip("/")
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        # 设置合理的超时时间 - AI_Run处理可能需要较长时间
        timeout = aiohttp.ClientTimeout(
            total=300,      # 总超时5分钟
            connect=30,     # 连接超时30秒  
            sock_read=60    # 读取超时60秒
        )
        self.session = aiohttp.ClientSession(timeout=timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def _ensure_session(self):
        """确保会话存在"""
        if not self.session or self.session.closed:
            # 设置合理的超时时间
            timeout = aiohttp.ClientTimeout(
                total=300,      # 总超时5分钟
                connect=30,     # 连接超时30秒
                sock_read=60    # 读取超时60秒
            )
            self.session = aiohttp.ClientSession(timeout=timeout)

    def _should_forward_to_frontend(self, event: Dict[str, Any]) -> bool:
        """
        判断事件是否应该转发给前端

        规则：
        1. internal.* 开头的事件 → 不转发
        2. INTERNAL_EVENTS 中的事件 → 不转发
        3. FRONTEND_VISIBLE_EVENTS 中的事件 → 转发
        4. 其他未知事件 → 记录警告并转发（向后兼容）
        """
        event_type = event.get("type", "")

        # internal.* 开头的都是内部事件
        if event_type.startswith("internal."):
            logger.debug(f"[Internal Event] {event_type}")
            return False

        # 已知的内部事件
        if event_type in self.INTERNAL_EVENTS:
            logger.debug(f"[Internal Event] {event_type}")
            return False

        # 前端可见事件
        if event_type in self.FRONTEND_VISIBLE_EVENTS:
            return True

        # 未知事件 - 记录警告但仍转发（向后兼容）
        logger.warning(f"[Unknown Event Type] {event_type} - forwarding to maintain compatibility")
        return True
    
    async def stream_computer_use_action(
        self,
        instruction: str,
        screenshot_base64: Optional[str] = None,
        additional_context: Optional[str] = None,
        uia_data: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        user_id: Optional[str] = None,
        project_id: Optional[str] = None,
        chat_id: Optional[str] = None,
        execution_result: Optional[Dict[str, Any]] = None,  # tool_call 执行结果
        attached_files: Optional[list] = None,  # 附加的文件/文件夹列表
        attached_images: Optional[list] = None,  # 附加的图片列表（base64）
        user_api_keys: Optional[Dict[str, str]] = None,  # 用户自有 API 密钥
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        调用AI_Run的流式CUA端点
        
        Args:
            instruction: 用户指令
            screenshot_base64: 截图的base64编码
            additional_context: 额外上下文
            task_id: 任务ID
            workflow_id: 工作流ID
            user_id: 用户ID
            project_id: 项目ID
            chat_id: 聊天会话ID
            execution_result: tool_call 执行结果（用于 Word/Excel 等需要回调的节点）
            attached_files: 附加的文件/文件夹列表
            
        Yields:
            Dict[str, Any]: CUA事件流
        """
        await self._ensure_session()
        
        # 构造请求体 - 按照AI_Run端点的要求
        # 注意：不使用 "default_workflow" 等字符串作为默认值，因为数据库期望 UUID 格式
        _uia = uia_data or {}

        # 校验 screen_width/screen_height 是否存在（坐标转换必需）
        if not (_uia.get("screen_width") and _uia.get("screen_height")):
            logger.warning(
                "[AIRunClient] uia_data missing screen_width/screen_height — "
                "AI_Run coordinate conversion may fall back to win32api"
            )

        payload = {
            "query": instruction,  # AI_Run期望的字段名
            "task_id": task_id or str(uuid.uuid4()),  # 使用 UUID 而不是 "default_task"
            "workflow_id": workflow_id,  # 可以为 None，不设置默认值
            "screenshot": screenshot_base64 or "",  # AI_Run期望的字段名
            "uia_data": _uia,
            "additional_context": additional_context or ""
        }
        
        # 添加可选字段
        if user_id:
            payload["user_id"] = user_id
        if project_id:
            payload["project_id"] = project_id
        if chat_id:
            payload["chat_id"] = chat_id
        if execution_result:
            payload["execution_result"] = execution_result
        if attached_files:
            payload["attached_files"] = attached_files
        if attached_images:
            payload["attached_images"] = attached_images
        if user_api_keys:
            payload["user_api_keys"] = user_api_keys
        
        url = f"{self.base_url}/generate_action_stream_langchain"
        
        # ===== 性能监测：记录 HTTP 请求开始时间 =====
        perf_http_start = time.time()
        perf_http_start_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        logger.info(f"[PERF_AIRUN] 🌐 开始发送 HTTP 请求到 AI_Run [时间: {perf_http_start_time_str}]")
        print(f"[PERF_AIRUN] 🌐 开始发送 HTTP 请求到 AI_Run [时间: {perf_http_start_time_str}]")
        
        try:
            async with self.session.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                # ===== 性能监测：记录 HTTP 响应状态码接收时间 =====
                perf_http_response = time.time()
                perf_http_connect_duration = perf_http_response - perf_http_start
                perf_http_response_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                logger.info(f"[PERF_AIRUN] 📡 收到 HTTP 响应状态码 [时间: {perf_http_response_time_str}] [{response.status}] [连接耗时: {perf_http_connect_duration:.3f}s]")
                print(f"[PERF_AIRUN] 📡 收到 HTTP 响应 [时间: {perf_http_response_time_str}] [{response.status}] [连接耗时: {perf_http_connect_duration:.3f}s]")
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"AI_Run服务错误 {response.status}: {error_text}")
                
                # ===== 性能监测：标记是否收到第一个 SSE 事件 =====
                perf_first_sse_received = False
                
                # 处理流式响应 (Server-Sent Events格式)
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    if not line:
                        continue

                    # 处理 SSE 格式: "data: {json}"
                    if line.startswith('data: '):
                        # ===== 性能监测：记录第一个 SSE 事件到达时间 =====
                        if not perf_first_sse_received:
                            perf_first_sse_time = time.time()
                            perf_first_sse_latency = perf_first_sse_time - perf_http_start
                            perf_first_sse_time_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                            logger.info(f"[PERF_AIRUN] ⚡ 收到第一个 SSE 数据包 [时间: {perf_first_sse_time_str}] [总延迟: {perf_first_sse_latency:.3f}s]")
                            print(f"[PERF_AIRUN] ⚡ 收到第一个 SSE 数据包 [时间: {perf_first_sse_time_str}] [总延迟: {perf_first_sse_latency:.3f}s]")
                            perf_first_sse_received = True
                        
                        json_str = line[6:]  # 移除 "data: " 前缀
                        if not json_str:
                            continue

                        try:
                            event = json.loads(json_str)

                            # ===== 调试：打印所有接收到的事件 =====
                            event_type = event.get("type", "unknown")

                            # DEBUG: 打印所有非 cua_delta 事件类型（用于排查事件流）
                            if event_type != "cua_delta":
                                print(f"[AI_RUN_CLIENT] 📥 收到事件: type={event_type}")

                            if event_type.startswith("internal."):
                                # 内部事件 - 只记录，不转发
                                print(f"[AI_RUN_CLIENT] 🔧 内部事件: type={event_type}, content_keys={list(event.get('content', {}).keys()) if isinstance(event.get('content'), dict) else type(event.get('content'))}")

                            # ===== 事件过滤：只转发前端可见事件 =====
                            if self._should_forward_to_frontend(event):
                                yield event
                            elif event_type == "final_result":
                                # 提取 token usage（仅传给 Backend，不传前端）
                                step_usage = event.get("content", {}).get("step_token_usage")
                                if step_usage:
                                    print(f"[AI_RUN_CLIENT] 💰 Token Usage from final_result: total_tokens={step_usage.get('total_tokens', 'N/A')}")
                                    yield {
                                        "type": "_internal_step_token_usage",
                                        "step_token_usage": step_usage,
                                    }
                            elif event_type == "internal.step_token_usage":
                                # 每次 step 结束都会发送的 token usage（不依赖 final_result）
                                step_usage = event.get("content", {})
                                if step_usage:
                                    print(f"[AI_RUN_CLIENT] 💰 Token Usage from internal event: total_tokens={step_usage.get('total_tokens', 'N/A')}")
                                    yield {
                                        "type": "_internal_step_token_usage",
                                        "step_token_usage": step_usage,
                                    }
                                else:
                                    print(f"[AI_RUN_CLIENT] ⚠️ internal.step_token_usage 事件 content 为空!")
                            # 其他内部事件已在上面记录日志

                        except json.JSONDecodeError as e:
                            logger.warning(f"解析AI_Run SSE事件失败: {json_str}, 错误: {e}")
                            continue
                    else:
                        # 跳过非data行 (如空行、注释等)
                        continue
                        
        except Exception as e:
            logger.error(f"调用AI_Run服务失败: {e}")
            # 生成错误事件
            yield {
                "type": "error",
                "content": f"AI_Run服务调用失败: {str(e)}"
            }
    
    async def health_check(self) -> bool:
        """健康检查"""
        created_here = False
        if not self.session or self.session.closed:
            # 与 _ensure_session 保持一致的 timeout 配置
            timeout = aiohttp.ClientTimeout(
                total=300,
                connect=30,
                sock_read=60,
            )
            self.session = aiohttp.ClientSession(timeout=timeout)
            created_here = True

        try:
            async with self.session.get(f"{self.base_url}/health") as response:
                return response.status == 200
        except Exception:
            return False
        finally:
            # 如果是 health_check 临时创建的 session，立即关闭，避免 Unclosed client session 警告
            if created_here and self.session and not self.session.closed:
                await self.session.close()
                self.session = None
    
    async def close(self):
        """关闭客户端"""
        if self.session and not self.session.closed:
            await self.session.close()
        self.session = None
    
    def __del__(self):
        """安全网：如果对象被垃圾回收但session未关闭，发出警告"""
        if hasattr(self, 'session') and self.session and not self.session.closed:
            logger.warning(
                "AIRunClient被回收但aiohttp session未关闭。请使用 'async with' 或显式调用 close()。"
            )


class CUAEventConverter:
    """CUA事件格式转换器

    注意：AI_Run 现在使用标准事件格式，此转换器仅做透传和验证。
    事件过滤工作在 AIRunClient 层完成。

    事件格式说明：
    - cua_delta: {type, cuaId, reasoning, kind} - 思考过程（planner/actor）
    - cua_update: {type, cuaId, content, kind} - 动作内容（actor）
    """

    # 前端可见事件类型（与 AIRunClient.FRONTEND_VISIBLE_EVENTS 保持一致）
    FRONTEND_VISIBLE_EVENTS = {
        "text",
        "client_request",
        "tool_call",           # GUI/Office 动作执行请求（新标准格式）
        "cua_start",
        "cua_delta",
        "cua_update",
        "cua_request",
        "cua_end",
        "error",
        "workflow_completed",
        "workflow_complete",
        "workflow_progress",
        "node_start",
        "node_end",
        "node_complete",
    }

    @staticmethod
    def convert_to_engineering_format(ai_run_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        透传事件（AI_Run 已生成标准格式）

        注意：过滤工作在 AIRunClient 层完成

        Args:
            ai_run_event: AI_Run的标准格式事件

        Returns:
            Dict[str, Any]: 直接返回原事件
        """
        return ai_run_event

    @staticmethod
    def is_frontend_visible(event: Dict[str, Any]) -> bool:
        """判断事件是否对前端可见"""
        event_type = event.get("type", "")

        # internal.* 开头的都是内部事件
        if event_type.startswith("internal."):
            return False

        return event_type in CUAEventConverter.FRONTEND_VISIBLE_EVENTS

    @staticmethod
    def is_planner_event(event: Dict[str, Any]) -> bool:
        """判断是否是planner事件"""
        return (
            event.get("type") == "cua_delta" and
            event.get("kind") == "planner"
        )

    @staticmethod
    def is_actor_event(event: Dict[str, Any]) -> bool:
        """判断是否是actor事件"""
        return event.get("kind") == "actor"