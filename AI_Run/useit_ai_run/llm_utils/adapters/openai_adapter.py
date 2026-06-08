"""
OpenAI模型适配器

基于LangChain实现的OpenAI模型支持
"""

import os
from typing import Dict, List, Any, Optional, AsyncGenerator
from langchain_openai import ChatOpenAI

from ..base.client import LangChainBasedClient, TokenUsage
from ..token_counter import TokenCounter


class OpenAIAdapter(LangChainBasedClient):
    """OpenAI模型适配器"""
    
    def __init__(
        self,
        model: str = "gpt-4o-mini",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        **kwargs
    ):
        # 获取API密钥
        if api_key is None:
            api_key = os.getenv("OPENAI_API_KEY")
        
        if not api_key:
            raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY environment variable or pass api_key parameter.")
        
        super().__init__(
            model=model,
            api_key=api_key,
            base_url=base_url,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs
        )
    
    def _create_langchain_llm(self, streaming: bool = False) -> ChatOpenAI:
        """创建LangChain ChatOpenAI实例"""
        kwargs = {
            "model": self.model,
            "openai_api_key": self.api_key,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "streaming": streaming,
        }

        # 如果有自定义base_url
        if self.base_url:
            kwargs["openai_api_base"] = self.base_url

        # 处理 response_format（需要通过 model_kwargs 传递给 OpenAI API）
        model_kwargs = {}
        extra_params_copy = self.extra_params.copy()
        if "response_format" in extra_params_copy:
            model_kwargs["response_format"] = extra_params_copy.pop("response_format")

        # 添加其他参数
        kwargs.update(extra_params_copy)

        # 如果有 model_kwargs，添加到参数中
        if model_kwargs:
            kwargs["model_kwargs"] = model_kwargs

        return ChatOpenAI(**kwargs)
    
    def calculate_cost(self, token_usage: TokenUsage) -> float:
        """计算OpenAI模型成本"""
        return TokenCounter.calculate_cost(token_usage, self.model)
    
    def _extract_token_usage(self, response) -> TokenUsage:
        """从OpenAI响应中提取token使用信息"""
        # LangChain ChatOpenAI的响应格式
        metadata = getattr(response, 'response_metadata', {})
        usage_info = metadata.get('token_usage', {})
        
        return TokenUsage(
            input_tokens=usage_info.get('prompt_tokens', 0),
            output_tokens=usage_info.get('completion_tokens', 0),
            total_tokens=usage_info.get('total_tokens', 0),
            model=self.model
        )


class GPTAdapter(OpenAIAdapter):
    """GPT模型适配器（OpenAI的别名）"""
    pass


class OpenAIResponsesAdapter(LangChainBasedClient):
    """
    OpenAI Responses API适配器
    
    专门用于支持gpt-5等新模型的Responses API
    """
    
    def __init__(
        self,
        model: str = "gpt-5.2",
        api_key: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        **kwargs
    ):
        # 检查是否为支持的模型
        if not model.startswith(('gpt-5', 'o1')):
            raise ValueError(f"OpenAI Responses API adapter only supports gpt-5 and o1 models, got {model}")
        
        super().__init__(
            model=model,
            api_key=api_key,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs
        )
    
    def _create_langchain_llm(self, streaming: bool = False):
        """
        对于Responses API，我们需要使用自定义的实现
        因为LangChain可能还不支持Responses API
        """
        # 这里我们将使用自定义的Responses API包装器
        from .responses_api_wrapper import ResponsesAPILLM
        
        return ResponsesAPILLM(
            model=self.model,
            api_key=self.api_key,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            streaming=streaming,
            **self.extra_params
        )
    
    def calculate_cost(self, token_usage: TokenUsage) -> float:
        """计算Responses API模型成本"""
        return TokenCounter.calculate_cost(token_usage, self.model)

    def _extract_token_usage(self, response) -> TokenUsage:
        """从Responses API响应中提取token使用信息"""
        # ResponsesAPILLM 的响应格式
        metadata = getattr(response, 'response_metadata', {})

        # token_usage 可能在 metadata 或 metadata['token_usage'] 中
        if 'token_usage' in metadata:
            usage_info = metadata['token_usage']
            return TokenUsage(
                input_tokens=usage_info.get('prompt_tokens', 0),
                output_tokens=usage_info.get('completion_tokens', 0),
                total_tokens=usage_info.get('total_tokens', 0),
                model=self.model
            )

        # 如果没有 token_usage，返回空统计
        return TokenUsage(
            input_tokens=0,
            output_tokens=0,
            total_tokens=0,
            model=self.model
        )