"""统一缓存模块

支持多种后端：
- sqlite: 本地 SQLite（开发/单机）
- supabase: Supabase PostgreSQL（小规模生产）
- redis: Redis（高并发生产）

## Caption 缓存
```python
from app.services.nodes.rag_node.rag.cache import get_caption_cache

cache = get_caption_cache()
cache.set("hash123", "这是图片描述")
caption = cache.get("hash123")
```

## Embedding 缓存
```python
from app.services.nodes.rag_node.rag.cache import create_cached_embedding
from llama_index.embeddings.openai import OpenAIEmbedding

base_model = OpenAIEmbedding()
cached_model = create_cached_embedding(base_model)
```

配置环境变量：
```bash
CAPTION_CACHE_BACKEND=sqlite  # 或 supabase, redis
```
"""

import os
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import CaptionCacheBackend

logger = logging.getLogger(__name__)

# 支持的后端类型
SUPPORTED_BACKENDS = ("sqlite", "supabase", "redis")


def create_caption_cache(backend: str | None = None) -> "CaptionCacheBackend":
    """创建 Caption 缓存实例
    
    Args:
        backend: 后端类型，可选 sqlite/supabase/redis
                 如果不指定，从环境变量 CAPTION_CACHE_BACKEND 读取
    
    Returns:
        缓存后端实例
    
    Raises:
        ValueError: 不支持的后端类型
        ImportError: 缺少必要的依赖
    """
    if backend is None:
        backend = os.environ.get("CAPTION_CACHE_BACKEND", "sqlite").lower()
    
    if backend not in SUPPORTED_BACKENDS:
        raise ValueError(
            f"不支持的缓存后端: {backend}，"
            f"支持的后端: {SUPPORTED_BACKENDS}"
        )
    
    logger.info(f"创建 Caption 缓存后端: {backend}")
    
    if backend == "sqlite":
        from .caption.sqlite_backend import SQLiteCaptionCache
        return SQLiteCaptionCache()
    
    elif backend == "supabase":
        from .caption.supabase_backend import SupabaseCaptionCache
        return SupabaseCaptionCache()
    
    elif backend == "redis":
        from .caption.redis_backend import RedisCaptionCache
        return RedisCaptionCache()
    
    # 不应该到这里
    raise ValueError(f"未知后端: {backend}")


# 单例缓存实例
_caption_cache: "CaptionCacheBackend | None" = None


def get_caption_cache() -> "CaptionCacheBackend":
    """获取 Caption 缓存单例"""
    global _caption_cache
    if _caption_cache is None:
        _caption_cache = create_caption_cache()
    return _caption_cache


def reset_caption_cache() -> None:
    """重置缓存单例（用于测试）"""
    global _caption_cache
    _caption_cache = None


# Embedding 缓存（从 embedding 子模块导出）
from .embedding import (
    EmbeddingCache,
    CachedEmbedding,
    create_cached_embedding,
    clear_embedding_cache,
)


__all__ = [
    # Caption 缓存
    "create_caption_cache",
    "get_caption_cache",
    "reset_caption_cache",
    "SUPPORTED_BACKENDS",
    # Embedding 缓存
    "EmbeddingCache",
    "CachedEmbedding",
    "create_cached_embedding",
    "clear_embedding_cache",
]
