"""
多模态RAG配置模块

支持配置不同的解析器策略：
1. 文本模式（默认）：使用 ParseUnstructured，仅处理文本
2. 多模态模式：使用 DoclingParser，支持图片和表格的LLM解析

推荐使用多模态模式处理包含图片、表格、图表的PDF文档。
"""

from __future__ import annotations

from enum import Enum
from typing import Literal


class ParserMode(str, Enum):
    """解析器模式"""
    
    TEXT = "text"  # 纯文本模式（默认）
    MULTIMODAL = "multimodal"  # 多模态模式（支持图片、表格）


class MultimodalConfig:
    """多模态RAG配置"""
    
    # 解析器模式
    parser_mode: ParserMode = ParserMode.TEXT
    
    # 多模态LLM模型（用于解析图片和表格）
    multimodal_llm_model: str = "gpt-5.1-mini"
    
    # 表格解析策略
    # - "llm": 使用LLM解析表格（高准确度，成本较高）
    # - "fast": 快速解析（低准确度，免费）
    table_parsing_strategy: Literal["llm", "fast"] = "llm"
    
    # 图片解析策略
    # - "llm": 使用LLM解析图片（高准确度，成本较高）
    # - "fast": 快速解析（低准确度，免费）
    image_parsing_strategy: Literal["llm", "fast"] = "llm"
    
    # LLM温度参数（0.0-1.0，越小越确定性）
    llm_temperature: float = 0.0
    
    # LLM缓存策略（减少重复调用成本）
    enable_cache: bool = True
    
    # 重试策略配置
    max_retries: int = 6
    
    @classmethod
    def create_text_mode(cls) -> "MultimodalConfig":
        """创建文本模式配置（默认）"""
        config = cls()
        config.parser_mode = ParserMode.TEXT
        return config
    
    @classmethod
    def create_multimodal_mode(
        cls,
        llm_model: str = "gpt-5.1-mini",
        table_strategy: Literal["llm", "fast"] = "llm",
        image_strategy: Literal["llm", "fast"] = "llm",
        temperature: float = 0.0,
        enable_cache: bool = True,
        max_retries: int = 6,
    ) -> "MultimodalConfig":
        """
        创建多模态模式配置
        
        Args:
            llm_model: 多模态LLM模型名称（推荐: gpt-5.1）
            table_strategy: 表格解析策略（llm=高精度，fast=快速）
            image_strategy: 图片解析策略（llm=高精度，fast=快速）
            temperature: LLM温度参数
            enable_cache: 是否启用缓存
            max_retries: 最大重试次数
        """
        config = cls()
        config.parser_mode = ParserMode.MULTIMODAL
        config.multimodal_llm_model = llm_model
        config.table_parsing_strategy = table_strategy
        config.image_parsing_strategy = image_strategy
        config.llm_temperature = temperature
        config.enable_cache = enable_cache
        config.max_retries = max_retries
        return config
    
    def __repr__(self) -> str:
        return (
            f"MultimodalConfig("
            f"mode={self.parser_mode.value}, "
            f"model={self.multimodal_llm_model}, "
            f"table={self.table_parsing_strategy}, "
            f"image={self.image_parsing_strategy})"
        )


# 默认配置实例
DEFAULT_CONFIG = MultimodalConfig.create_text_mode()

# 推荐的多模态配置
RECOMMENDED_MULTIMODAL_CONFIG = MultimodalConfig.create_multimodal_mode(
    llm_model="gpt-5.1-mini",
    table_strategy="llm",
    image_strategy="llm",
)


__all__ = [
    "ParserMode",
    "MultimodalConfig",
    "DEFAULT_CONFIG",
    "RECOMMENDED_MULTIMODAL_CONFIG",
]

