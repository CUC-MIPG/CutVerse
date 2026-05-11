"""
Computer Use Agent (CUA) 主类
用于调用不同厂商的 Computer Use Agent API
支持传统模式(OpenAI/Gemini)和AI_Run模式
"""
import os
import json
import asyncio
import httpx
from typing import Dict, Any, List, Optional, AsyncGenerator
from dotenv import load_dotenv

from app.prompts.agent.cua import CUA_DEFAULT_SYSTEM_PROMPT
from app.services.workflow.ai_run_client import AIRunClient, CUAEventConverter

load_dotenv()


class CUAAgent:
    """
    Computer Use Agent - HTTP 客户端
    通过调用 AI_Run 的流式 API 来执行 Computer Use 操作
    """

    def __init__(
        self,
        provider: str = "airun",  # 默认使用 AI_Run
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        ai_run_url: Optional[str] = None,
        excluded_predefined_functions: Optional[List[str]] = None,
        ai_run_url: Optional[str] = None,
        use_ai_run: bool = False,
    ):
        """
        初始化 CUA Agent

        Args:
            provider: 厂商名称，支持 "openai"、"gemini" 或 "ai_run"
            model: 模型名称
                - OpenAI: 默认 "computer-use-preview"
                - Gemini: 默认 "gemini-2.5-computer-use-preview-10-2025"
                - AI_Run: 模型由AI_Run服务管理
            api_key: API key（如果不提供，会从环境变量读取）
            api_base: API base URL（仅 OpenAI 支持）
            excluded_predefined_functions: 排除的预定义函数列表（仅 Gemini 支持）
            ai_run_url: AI_Run服务的URL（默认 http://localhost:8001）
            use_ai_run: 是否使用AI_Run模式（优先级高于provider参数）
        """
        # 如果显式指定使用AI_Run，则覆盖provider
        if use_ai_run or provider.lower() == "ai_run":
            self.provider = "ai_run"
            self.use_ai_run = True
            self.ai_run_url = ai_run_url or "http://localhost:8001"
            self.ai_run_client = AIRunClient(base_url=self.ai_run_url)
            self.event_converter = CUAEventConverter()
            self.model_name = model or "ai_run_langchain"
            print(f"[INFO] CUAAgent: Initialized with AI_Run mode, url={self.ai_run_url}")
            
        else:
            # 传统模式
            self.provider = provider.lower()
            self.use_ai_run = False
            
            # 根据厂商设置默认模型
            if model is None:
                if self.provider == "openai":
                    model = "computer-use-preview"
                elif self.provider == "gemini":
                    model = "gemini-2.5-computer-use-preview-10-2025"
                else:
                    raise ValueError(f"Unsupported provider: {provider}. Please specify a model.")
            
            self.model_name = model
            
            # 根据厂商初始化相应的实现
            if self.provider == "openai":
                self.cua_impl = OpenAICUA(
                    model=model,
                    api_key=api_key,
                    api_base=api_base
                )
                print(f"[INFO] CUAAgent: Initialized with OpenAI provider, model={model}")
                
            elif self.provider == "gemini":
                self.cua_impl = GeminiCUA(
                    model=model,
                    api_key=api_key,
                    excluded_predefined_functions=excluded_predefined_functions
                )
                print(f"[INFO] CUAAgent: Initialized with Gemini provider, model={model}")
                if excluded_predefined_functions:
                    print(f"[INFO] CUAAgent: Excluded functions: {excluded_predefined_functions}")
            else:
                raise ValueError(
                    f"Unsupported provider: {provider}. "
                    f"Supported providers: 'openai', 'gemini', 'ai_run'"
                )
        
        # 默认系统提示词（从集中管理模块导入）
        self.system_prompt = CUA_DEFAULT_SYSTEM_PROMPT

        # HTTP 客户端
        self.http_client = httpx.AsyncClient(timeout=300.0)  # 5分钟超时

        print(f"[INFO] CUAAgent: Initialized with AI_Run backend")
        print(f"[INFO] CUAAgent: AI_Run URL={self.ai_run_url}, model={model}")

    async def a_run(
        self,
        input_text: str,
        messages: Optional[List[Dict[str, Any]]] = None,
        system: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        images: Optional[List[str]] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        运行 CUA Agent (异步)

        通过调用 AI_Run 的流式 API 来执行操作

        Args:
            input_text: 用户输入的文本
            messages: 可选的消息历史列表（当前版本暂不使用）
            system: 可选的系统提示词（当前版本暂不使用）
            session_id: 会话 ID，用于追踪
            user_id: 用户 ID，用于追踪
            images: 可选的图片列表 (Base64 字符串)
            **kwargs: 其他参数，会传递给底层的 generate_action 方法
            
        Yields:
            包含 action、文本、状态等信息的字典
        """
        if self.use_ai_run:
            # AI_Run模式
            async for event in self._run_ai_run_mode(
                input_text=input_text,
                system=system,
                images=images,
                session_id=session_id,
                user_id=user_id,
                **kwargs
            ):
                yield event
        else:
            # 传统模式
            async for event in self._run_traditional_mode(
                input_text=input_text,
                messages=messages,
                system=system,
                session_id=session_id,
                user_id=user_id,
                images=images,
                **kwargs
            ):
                yield event
    
    async def _run_ai_run_mode(
        self,
        input_text: str,
        system: Optional[str] = None,
        images: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """AI_Run模式的执行逻辑"""
        # 处理截图
        screenshot_base64 = None
        if images and len(images) > 0:
            # 取第一张图片作为截图
            screenshot_base64 = images[0]
            if not screenshot_base64.startswith("data:"):
                screenshot_base64 = f"data:image/png;base64,{screenshot_base64}"
        
        # 构造额外上下文
        additional_context = system or self.system_prompt
        if session_id:
            additional_context += f"\n\nSession ID: {session_id}"
        if user_id:
            additional_context += f"\nUser ID: {user_id}"
        
        # 调用AI_Run服务
        async with self.ai_run_client:
            async for ai_run_event in self.ai_run_client.stream_computer_use_action(
                instruction=input_text,
                screenshot_base64=screenshot_base64,
                additional_context=additional_context
            ):
                # 转换事件格式
                converted_event = self.event_converter.convert_to_engineering_format(ai_run_event)
                yield converted_event
    
    async def _run_traditional_mode(
        self,
        input_text: str,
        messages: Optional[List[Dict[str, Any]]] = None,
        system: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
        images: Optional[List[str]] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """传统模式的执行逻辑"""
        # 准备消息列表
        if messages is None:
            messages = []
        
        # 构造当前用户输入 content
        # 如果有图片，构造 multimodal content
        current_content: Any = input_text
        if images:
            current_content = [{"type": "text", "text": input_text}]
            for img_b64 in images:
                # 简单补全 data uri 前缀 (如果前端只传了 base64 body)
                url = img_b64 if img_b64.startswith("data:") else f"data:image/png;base64,{img_b64}"
                current_content.append({
                    "type": "image_url",
                    "image_url": {"url": url}
                })

    def set_system_prompt(self, prompt: str):
        """
        设置系统提示词

        Args:
            prompt: 新的系统提示词

        注意: 当前 HTTP 客户端版本暂不支持自定义系统提示词
        """
        self.system_prompt = prompt
        print("[WARN] CUAAgent HTTP client: Custom system prompts are not yet supported")

    async def close(self):
        """关闭 HTTP 客户端"""
        await self.http_client.aclose()


if __name__ == "__main__":
    # 测试代码
    import asyncio

    async def main():
        print("=" * 60)
        print("Testing AI_Run CUA Agent (HTTP Client)")
        print("=" * 60)

        agent = CUAAgent(
            model="oai-operator",
            ai_run_url="http://localhost:8000"
        )
        print("AI_Run CUA Agent initialized. Running test...")

        # 模拟一个简单的截图（需要实际的 base64 图片）
        test_screenshot = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="

        async for event in agent.a_run(
            "Click the submit button",
            session_id="test-session",
            images=[test_screenshot]
        ):
            print(f"Event: {event}")

        await agent.close()

    asyncio.run(main())
