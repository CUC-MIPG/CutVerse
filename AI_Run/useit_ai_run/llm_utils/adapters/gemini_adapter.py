"""
Gemini模型适配器

基于LangChain实现的Gemini模型支持
"""

import os
from typing import Optional
from ..base.client import LangChainBasedClient, TokenUsage
from ..token_counter import TokenCounter


class GeminiAdapter(LangChainBasedClient):
    """Gemini模型适配器"""
    
    def __init__(
        self,
        model: str = "gemini-1.5-flash",
        api_key: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        **kwargs
    ):
        # 获取API密钥
        if api_key is None:
            api_key = os.getenv("GOOGLE_API_KEY")
        
        if not api_key:
            raise ValueError("Google API key is required. Set GOOGLE_API_KEY environment variable or pass api_key parameter.")
        
        super().__init__(
            model=model,
            api_key=api_key,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs
        )
    
    def _create_langchain_llm(self, streaming: bool = False):
        """创建LangChain Gemini实例"""
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI, HarmCategory, HarmBlockThreshold
        except ImportError:
            raise ImportError("langchain-google-genai is required for Gemini support. Install with: pip install langchain-google-genai")
        
        # 禁用安全过滤，避免响应被截断
        safety_settings = {
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
        }
        
        kwargs = {
            "model": self.model,
            "google_api_key": self.api_key,
            "temperature": self.temperature,
            "max_output_tokens": self.max_tokens,
            "streaming": streaming,
            "safety_settings": safety_settings,
        }
        
        # 添加其他参数
        kwargs.update(self.extra_params)
        
        return ChatGoogleGenerativeAI(**kwargs)
    
    def calculate_cost(self, token_usage: TokenUsage) -> float:
        """计算Gemini模型成本"""
        return TokenCounter.calculate_cost(token_usage, self.model)
    
    def _extract_token_usage(self, response) -> TokenUsage:
        """从Gemini响应中提取token使用信息"""
        metadata = getattr(response, 'response_metadata', {})
        
        # 调试日志：打印完整的 response_metadata
        self.logger.debug(f"[GeminiAdapter] response_metadata keys: {list(metadata.keys())}")
        self.logger.debug(f"[GeminiAdapter] response_metadata: {metadata}")
        
        # Gemini的usage信息可能在不同的字段
        usage_info = metadata.get('usage_metadata', {}) or metadata.get('token_usage', {})
        
        # 调试日志：打印 usage_info
        self.logger.debug(f"[GeminiAdapter] usage_info: {usage_info}")
        
        input_tokens = usage_info.get('prompt_token_count', 0) or usage_info.get('input_tokens', 0)
        output_tokens = usage_info.get('candidates_token_count', 0) or usage_info.get('output_tokens', 0)
        total_tokens = usage_info.get('total_token_count', 0) or (input_tokens + output_tokens)
        
        self.logger.debug(f"[GeminiAdapter] Extracted tokens - input: {input_tokens}, output: {output_tokens}, total: {total_tokens}")
        
        return TokenUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            model=self.model
        )


class GoogleAdapter(GeminiAdapter):
    """Google模型适配器（Gemini的别名）"""
    pass