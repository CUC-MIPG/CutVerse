"""
Computer Use Agent (CUA) 主类
用于调用不同厂商的 Computer Use Agent API
"""
import os
from typing import Dict, Any, List, Optional, AsyncGenerator
from dotenv import load_dotenv
from langchain.tools import tool

from app.services.agent.cua.openai_cua import OpenAICUA
from app.services.agent.cua.gemini_cua import GeminiCUA
from app.prompts.agent.cua import CUA_DEFAULT_SYSTEM_PROMPT

load_dotenv()


class CUAAgent:
    """
    Computer Use Agent 主类
    根据配置的厂商和模型，调用相应的 CUA 实现
    支持 OpenAI 和 Google Gemini 两种提供商
    """
    
    def __init__(
        self,
        provider: str = "gemini",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
        excluded_predefined_functions: Optional[List[str]] = None,
    ):
        """
        初始化 CUA Agent
        
        Args:
            provider: 厂商名称，支持 "openai" 或 "gemini"
            model: 模型名称
                - OpenAI: 默认 "computer-use-preview"
                - Gemini: 默认 "gemini-2.5-computer-use-preview-10-2025"
            api_key: API key（如果不提供，会从环境变量读取）
            api_base: API base URL（仅 OpenAI 支持）
            excluded_predefined_functions: 排除的预定义函数列表（仅 Gemini 支持）
        """
        self.provider = provider.lower()
        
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
                f"Supported providers: 'openai', 'gemini'"
            )
        
        # 默认系统提示词（从集中管理模块导入）
        self.system_prompt = CUA_DEFAULT_SYSTEM_PROMPT
    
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
        
        Args:
            input_text: 用户输入的文本
            messages: 可选的消息历史列表
            system: 可选的系统提示词，如果为 None 则使用默认的
            session_id: 会话 ID，用于追踪
            user_id: 用户 ID，用于追踪
            images: 可选的图片列表 (Base64 字符串)
            **kwargs: 其他参数，会传递给底层的 generate_action 方法
            
        Yields:
            包含 action、文本、状态等信息的字典
        """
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

        # 添加当前用户输入 (如果 current_content 不为空)
        if current_content:
             messages.append({
                "role": "user",
                "content": current_content
            })
        
        # 使用提供的系统提示词或默认的
        system_prompt = system if system is not None else self.system_prompt
        
        # 添加元数据到 kwargs
        if session_id:
            kwargs["metadata"] = kwargs.get("metadata", {})
            kwargs["metadata"]["session_id"] = session_id
        if user_id:
            kwargs["metadata"] = kwargs.get("metadata", {})
            kwargs["metadata"]["user_id"] = user_id
        
        # 调用底层的 generate_action 方法
        async for event in self.cua_impl.generate_action(
            messages=messages,
            system=system_prompt,
            **kwargs
        ):
            yield event
    
    def set_system_prompt(self, prompt: str):
        """
        设置系统提示词
        
        Args:
            prompt: 新的系统提示词
        """
        self.system_prompt = prompt


if __name__ == "__main__":
    # 测试代码
    import asyncio
    
    async def main():
        # 测试 OpenAI
        print("=" * 60)
        print("Testing OpenAI CUA")
        print("=" * 60)
        agent_openai = CUAAgent(provider="openai", model="computer-use-preview")
        print("OpenAI CUA Agent initialized. Running test...")
        
        async for event in agent_openai.a_run(
            "Take a screenshot of the current screen",
            session_id="test-session-openai"
        ):
            print(event)
        
        # 测试 Gemini
        print("\n" + "=" * 60)
        print("Testing Gemini CUA")
        print("=" * 60)
        agent_gemini = CUAAgent(
            provider="gemini",
            model="gemini-2.5-computer-use-preview-10-2025"
        )
        print("Gemini CUA Agent initialized. Running test...")
        
        async for event in agent_gemini.a_run(
            "Take a screenshot of the current screen",
            session_id="test-session-gemini"
        ):
            print(event)
    
    asyncio.run(main())
