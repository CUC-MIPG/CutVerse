"""
Embedding 缓存集成模块

为 LlamaIndex 0.10+ 版本提供 embedding 缓存功能。

由于新版 LlamaIndex 移除了 Settings.cache，本模块实现了一个缓存包装器，
使用 SQLite 来存储 embedding 结果。

使用示例：
    ```python
    from app.services.nodes.rag_node.rag.cache.embedding import create_cached_embedding
    from llama_index.embeddings.openai import OpenAIEmbedding
    
    # 创建基础 embedding 模型
    base_model = OpenAIEmbedding(embed_batch_size=32, api_key=api_key)
    
    # 包装为带缓存的模型
    cached_model = create_cached_embedding(
        base_model=base_model,
        cache_dir="/path/to/cache",
        enable_cache=True,
    )
    
    # 正常使用，缓存自动生效
    embeddings = cached_model.get_text_embedding_batch(["text1", "text2"])
    ```
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from llama_index.core.base.embeddings.base import BaseEmbedding
except ImportError:  # pragma: no cover
    BaseEmbedding = object  # type: ignore[misc, assignment]

logger = logging.getLogger(__name__)


class EmbeddingCache:
    """Embedding 缓存管理器（基于 SQLite）"""
    
    def __init__(self, cache_dir: str | Path, cache_name: str = "embeddings"):
        """初始化缓存管理器
        
        Args:
            cache_dir: 缓存目录路径
            cache_name: 缓存数据库名称（不含扩展名）
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.db_path = self.cache_dir / f"{cache_name}.db"
        self._init_db()
        
        logger.info(f"💾 Embedding 缓存已初始化: {self.db_path}")
    
    def _init_db(self) -> None:
        """初始化数据库表"""
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    text_hash TEXT PRIMARY KEY,
                    embedding BLOB NOT NULL,
                    dimension INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_created_at 
                ON embeddings(created_at)
            """)
            conn.commit()
        finally:
            conn.close()
    
    @staticmethod
    def _hash_text(text: str) -> str:
        """生成文本的哈希值"""
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    
    def get(self, text: str) -> Optional[List[float]]:
        """获取单个文本的缓存 embedding"""
        text_hash = self._hash_text(text)
        
        conn = sqlite3.connect(str(self.db_path))
        try:
            cursor = conn.execute(
                "SELECT embedding FROM embeddings WHERE text_hash = ?",
                (text_hash,)
            )
            row = cursor.fetchone()
            if row:
                return json.loads(row[0])
            return None
        finally:
            conn.close()
    
    def get_batch(self, texts: List[str]) -> Dict[str, List[float]]:
        """批量获取文本的缓存 embedding"""
        if not texts:
            return {}
        
        text_to_hash = {text: self._hash_text(text) for text in texts}
        hashes = list(text_to_hash.values())
        
        results = {}
        conn = sqlite3.connect(str(self.db_path))
        try:
            placeholders = ','.join('?' * len(hashes))
            cursor = conn.execute(
                f"SELECT text_hash, embedding FROM embeddings WHERE text_hash IN ({placeholders})",
                hashes
            )
            
            hash_to_embedding = {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
            
            for text, text_hash in text_to_hash.items():
                if text_hash in hash_to_embedding:
                    results[text] = hash_to_embedding[text_hash]
        finally:
            conn.close()
        
        return results
    
    def save(self, text: str, embedding: List[float]) -> None:
        """保存单个文本的 embedding"""
        text_hash = self._hash_text(text)
        embedding_json = json.dumps(embedding)
        dimension = len(embedding)
        
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO embeddings (text_hash, embedding, dimension)
                VALUES (?, ?, ?)
                """,
                (text_hash, embedding_json, dimension)
            )
            conn.commit()
        finally:
            conn.close()
    
    def save_batch(self, text_embedding_pairs: List[tuple[str, List[float]]]) -> None:
        """批量保存文本的 embedding"""
        if not text_embedding_pairs:
            return
        
        data = [
            (
                self._hash_text(text),
                json.dumps(embedding),
                len(embedding)
            )
            for text, embedding in text_embedding_pairs
        ]
        
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.executemany(
                """
                INSERT OR REPLACE INTO embeddings (text_hash, embedding, dimension)
                VALUES (?, ?, ?)
                """,
                data
            )
            conn.commit()
        finally:
            conn.close()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        conn = sqlite3.connect(str(self.db_path))
        try:
            cursor = conn.execute("SELECT COUNT(*) FROM embeddings")
            total_entries = cursor.fetchone()[0]
        finally:
            conn.close()
        
        db_size_mb = 0.0
        if self.db_path.exists():
            db_size_mb = self.db_path.stat().st_size / (1024 * 1024)
        
        return {
            "backend": "sqlite",
            "total_entries": total_entries,
            "db_size_mb": round(db_size_mb, 3),
            "db_path": str(self.db_path),
        }


class CachedEmbedding(BaseEmbedding):
    """带缓存的 Embedding 模型包装器（继承自 BaseEmbedding）。"""

    base_model: BaseEmbedding  # 基础 embedding 模型
    cache_dir: str
    cache_name: str = "embeddings"
    enable_cache: bool = True
    cache: Optional[EmbeddingCache] = None

    def __init__(
        self,
        base_model: BaseEmbedding,
        cache_dir: str | Path,
        cache_name: str = "embeddings",
        enable_cache: bool = True,
    ):
        cache_dir = str(Path(cache_dir).resolve())
        cache_obj = EmbeddingCache(cache_dir, cache_name) if enable_cache else None

        super().__init__(
            base_model=base_model,
            cache_dir=cache_dir,
            cache_name=cache_name,
            enable_cache=enable_cache,
            cache=cache_obj,
        )

        if enable_cache:
            logger.info("✅ Embedding 缓存已启用")
        else:
            logger.info("❌ Embedding 缓存未启用")
    
    def _get_text_embedding(self, text: str) -> List[float]:
        """同步获取单个文本的 embedding（带缓存）
        
        这是 BaseEmbedding 要求的抽象方法。
        """
        if self.enable_cache and self.cache:
            cached_embedding = self.cache.get(text)
            if cached_embedding is not None:
                return cached_embedding
        
        # 调用基础模型的内部方法
        if hasattr(self.base_model, "_get_text_embedding"):
            embedding = self.base_model._get_text_embedding(text)
        else:
            # 如果没有内部方法，使用公共方法
            embedding = self.base_model.get_text_embedding(text)
        
        if self.enable_cache and self.cache:
            self.cache.save(text, embedding)
        
        return embedding
    
    def get_text_embedding(self, text: str) -> List[float]:
        """获取单个文本的 embedding（带缓存）- 公共方法"""
        return self._get_text_embedding(text)
    
    def _get_query_embedding(self, query: str) -> List[float]:
        """同步获取查询的 embedding（带缓存）
        
        这是 BaseEmbedding 要求的抽象方法。
        """
        # 查询 embedding 通常与文本 embedding 相同，但可以单独缓存
        if self.enable_cache and self.cache:
            # 使用不同的 key 前缀来区分查询和文本
            query_key = f"query:{query}"
            cached_embedding = self.cache.get(query_key)
            if cached_embedding is not None:
                return cached_embedding
        
        # 调用基础模型的查询方法
        if hasattr(self.base_model, "_get_query_embedding"):
            embedding = self.base_model._get_query_embedding(query)
        elif hasattr(self.base_model, "get_query_embedding"):
            embedding = self.base_model.get_query_embedding(query)
        else:
            # 如果没有专门的查询方法，使用文本方法
            if hasattr(self.base_model, "_get_text_embedding"):
                embedding = self.base_model._get_text_embedding(query)
            else:
                embedding = self.base_model.get_text_embedding(query)
        
        if self.enable_cache and self.cache:
            query_key = f"query:{query}"
            self.cache.save(query_key, embedding)
        
        return embedding
    
    def get_query_embedding(self, query: str) -> List[float]:
        """获取查询的 embedding（带缓存）- 公共方法"""
        return self._get_query_embedding(query)
    
    async def _aget_text_embedding(self, text: str) -> List[float]:
        """异步获取单个文本的 embedding（带缓存）
        
        这是 BaseEmbedding 要求的异步方法，Pathway 会调用它。
        """
        if self.enable_cache and self.cache:
            cached_embedding = self.cache.get(text)
            if cached_embedding is not None:
                return cached_embedding
        
        # 调用基础模型的异步方法
        if hasattr(self.base_model, "_aget_text_embedding"):
            embedding = await self.base_model._aget_text_embedding(text)
        else:
            # 如果没有异步方法，使用同步方法（在异步上下文中）
            if hasattr(self.base_model, "_get_text_embedding"):
                embedding = await asyncio.to_thread(self.base_model._get_text_embedding, text)
            else:
                embedding = await asyncio.to_thread(self.base_model.get_text_embedding, text)
        
        if self.enable_cache and self.cache:
            self.cache.save(text, embedding)
        
        return embedding
    
    async def _aget_query_embedding(self, query: str) -> List[float]:
        """异步获取查询的 embedding（带缓存）
        
        这是 BaseEmbedding 要求的抽象方法。
        """
        # 查询 embedding 通常与文本 embedding 相同，但可以单独缓存
        if self.enable_cache and self.cache:
            query_key = f"query:{query}"
            cached_embedding = self.cache.get(query_key)
            if cached_embedding is not None:
                return cached_embedding
        
        # 调用基础模型的异步查询方法
        if hasattr(self.base_model, "_aget_query_embedding"):
            embedding = await self.base_model._aget_query_embedding(query)
        elif hasattr(self.base_model, "_get_query_embedding"):
            embedding = await asyncio.to_thread(self.base_model._get_query_embedding, query)
        elif hasattr(self.base_model, "get_query_embedding"):
            embedding = await asyncio.to_thread(self.base_model.get_query_embedding, query)
        else:
            # 如果没有专门的查询方法，使用文本方法
            if hasattr(self.base_model, "_aget_text_embedding"):
                embedding = await self.base_model._aget_text_embedding(query)
            else:
                if hasattr(self.base_model, "_get_text_embedding"):
                    embedding = await asyncio.to_thread(self.base_model._get_text_embedding, query)
                else:
                    embedding = await asyncio.to_thread(self.base_model.get_text_embedding, query)
        
        if self.enable_cache and self.cache:
            query_key = f"query:{query}"
            self.cache.save(query_key, embedding)
        
        return embedding
    
    async def _aget_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        """异步批量获取文本的 embedding（带缓存）
        
        这是 BaseEmbedding 要求的异步批量方法。
        """
        if not texts:
            return []
        
        cached_results = {}
        texts_to_embed = texts
        
        if self.enable_cache and self.cache:
            cached_results = self.cache.get_batch(texts)
            texts_to_embed = [text for text in texts if text not in cached_results]
        
        new_embeddings = {}
        if texts_to_embed:
            # 调用基础模型的异步批量方法
            if hasattr(self.base_model, "_aget_text_embeddings"):
                embeddings = await self.base_model._aget_text_embeddings(texts_to_embed)
            elif hasattr(self.base_model, "get_text_embedding_batch"):
                # 如果没有异步批量方法，使用同步方法（在异步上下文中）
                embeddings = await asyncio.to_thread(
                    self.base_model.get_text_embedding_batch,
                    texts_to_embed
                )
            else:
                # 回退到单个调用
                embeddings = []
                for text in texts_to_embed:
                    if hasattr(self.base_model, "_aget_text_embedding"):
                        emb = await self.base_model._aget_text_embedding(text)
                    else:
                        if hasattr(self.base_model, "_get_text_embedding"):
                            emb = await asyncio.to_thread(self.base_model._get_text_embedding, text)
                        else:
                            emb = await asyncio.to_thread(self.base_model.get_text_embedding, text)
                    embeddings.append(emb)
            
            new_embeddings = dict(zip(texts_to_embed, embeddings))
            
            if self.enable_cache and self.cache:
                self.cache.save_batch(list(new_embeddings.items()))
        
        all_results = {**cached_results, **new_embeddings}
        return [all_results[text] for text in texts]
    
    def get_text_embedding_batch(
        self,
        texts: List[str],
        show_progress: bool = False,
    ) -> List[List[float]]:
        """批量获取文本的 embedding（带缓存）"""
        if not texts:
            return []
        
        cached_results = {}
        texts_to_embed = texts
        
        if self.enable_cache and self.cache:
            cached_results = self.cache.get_batch(texts)
            texts_to_embed = [text for text in texts if text not in cached_results]
            
            if cached_results:
                logger.debug(
                    f"📦 批量查询: {len(texts)} 条，"
                    f"命中 {len(cached_results)} 条，"
                    f"需计算 {len(texts_to_embed)} 条"
                )
        
        new_embeddings = {}
        if texts_to_embed:
            embeddings = self.base_model.get_text_embedding_batch(
                texts_to_embed,
                show_progress=show_progress
            )
            new_embeddings = dict(zip(texts_to_embed, embeddings))
            
            if self.enable_cache and self.cache:
                self.cache.save_batch(list(new_embeddings.items()))
        
        all_results = {**cached_results, **new_embeddings}
        return [all_results[text] for text in texts]
    
    
    def get_stats(self) -> Optional[Dict[str, Any]]:
        """获取缓存统计信息"""
        if self.enable_cache and self.cache:
            return self.cache.get_stats()
        return None
    
    def print_stats(self) -> None:
        """打印缓存统计信息"""
        if self.enable_cache and self.cache:
            stats = self.cache.get_stats()
            print("\n" + "="*50)
            print("📊 Embedding 缓存统计")
            print("="*50)
            print(f"缓存条目数: {stats['total_entries']:,}")
            print(f"数据库大小: {stats['db_size_mb']:.2f} MB")
            print(f"数据库路径: {stats['db_path']}")
            print("="*50 + "\n")
        else:
            print("❌ 缓存未启用")
    
    def __getattr__(self, name: str) -> Any:
        """代理所有其他属性和方法到基础模型"""
        return getattr(self.base_model, name)


def create_cached_embedding(
    base_model: BaseEmbedding,
    cache_dir: Optional[str | Path] = None,
    cache_name: str = "embeddings",
    enable_cache: bool = True,
) -> CachedEmbedding:
    """工厂函数：创建带缓存的 embedding 模型
    
    Args:
        base_model: 基础 embedding 模型
        cache_dir: 缓存目录
        cache_name: 缓存名称
        enable_cache: 是否启用缓存
        
    Returns:
        带缓存的 embedding 模型
    """
    if cache_dir is None:
        # 优先使用统一配置，否则从环境变量读取
        try:
            from ...cache_config import get_cache_config
            cache_dir = str(get_cache_config().embedding_cache_dir)
        except ImportError:
            cache_dir = os.environ.get("EMBEDDING_CACHE_DIR", "./.rag_cache/embedding")
    cache_dir = str(Path(cache_dir).resolve())

    if BaseEmbedding != object and not isinstance(base_model, BaseEmbedding):
        raise TypeError("base_model 必须是 LlamaIndex BaseEmbedding 的实例")

    return CachedEmbedding(
        base_model=base_model,
        cache_dir=cache_dir,
        cache_name=cache_name,
        enable_cache=enable_cache,
    )


def clear_embedding_cache(
    cache_dir: Optional[str | Path] = None,
    cache_name: str = "openai_embeddings",
) -> None:
    """清空 embedding 缓存
    
    Args:
        cache_dir: 缓存目录（如果为 None，使用默认目录）
        cache_name: 缓存数据库名称（默认 "openai_embeddings"）
    """
    if cache_dir is None:
        try:
            from ...cache_config import get_cache_config
            cache_dir = get_cache_config().embedding_cache_dir
        except ImportError:
            cache_dir = Path(os.environ.get("EMBEDDING_CACHE_DIR", "./.rag_cache/embedding"))
    
    cache_dir = Path(cache_dir)
    cache_db_path = cache_dir / f"{cache_name}.db"
    
    if cache_db_path.exists():
        try:
            cache_db_path.unlink()
            logger.info(f"🗑️  已清空 embedding 缓存: {cache_db_path}")
        except Exception as e:
            logger.error(f"清空缓存失败: {e}")
    else:
        logger.info(f"缓存文件不存在，无需清空: {cache_db_path}")


__all__ = [
    "EmbeddingCache",
    "CachedEmbedding",
    "create_cached_embedding",
    "clear_embedding_cache",
]

