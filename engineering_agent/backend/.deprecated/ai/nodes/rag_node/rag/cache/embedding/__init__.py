"""Embedding 缓存模块

为 LlamaIndex 提供 embedding 缓存功能。
"""

from .embedding_cache import (
    EmbeddingCache,
    CachedEmbedding,
    create_cached_embedding,
    clear_embedding_cache,
)

__all__ = [
    "EmbeddingCache",
    "CachedEmbedding",
    "create_cached_embedding",
    "clear_embedding_cache",
]

