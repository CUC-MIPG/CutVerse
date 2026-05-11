"""
CUA (Computer Use Agent) 模块
包含不同厂商的 Computer Use Agent 实现
"""
from typing import Optional, List
from .openai_cua import OpenAICUA
from .gemini_cua import GeminiCUA


def create_cua(
    provider: str = "openai",
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    excluded_predefined_functions: Optional[List[str]] = None,
):
    """
    创建 CUA 实例的工厂函数
    
    Args:
        provider: 提供商，支持 "openai" 或 "gemini"
        model: 模型名称（可选，会根据 provider 使用默认值）
        api_key: API key（可选，会从环境变量读取）
        api_base: API base URL（仅 OpenAI 支持）
        excluded_predefined_functions: 排除的预定义函数列表（仅 Gemini 支持）
    
    Returns:
        OpenAICUA 或 GeminiCUA 实例
        
    Examples:
        >>> # 使用 OpenAI
        >>> cua = create_cua(provider="openai")
        >>> 
        >>> # 使用 Gemini
        >>> cua = create_cua(provider="gemini")
        >>> 
        >>> # 使用 Gemini 并排除某些函数
        >>> cua = create_cua(
        ...     provider="gemini",
        ...     excluded_predefined_functions=["drag_and_drop"]
        ... )
    """
    provider = provider.lower()
    
    if provider == "openai":
        if model is None:
            model = "computer-use-preview"
        return OpenAICUA(
            model=model,
            api_key=api_key,
            api_base=api_base
        )
    elif provider == "gemini":
        if model is None:
            model = "gemini-2.5-computer-use-preview-10-2025"
        return GeminiCUA(
            model=model,
            api_key=api_key,
            excluded_predefined_functions=excluded_predefined_functions
        )
    else:
        raise ValueError(
            f"Unsupported provider: {provider}. "
            f"Supported providers: 'openai', 'gemini'"
        )


# 导入 CUAAgent（统一接口）
try:
    from ..cua_agent import CUAAgent
    __all__ = ["OpenAICUA", "GeminiCUA", "CUAAgent", "create_cua"]
except ImportError:
    # 如果导入失败（可能是循环导入），只导出基础类和工厂函数
    __all__ = ["OpenAICUA", "GeminiCUA", "create_cua"]

