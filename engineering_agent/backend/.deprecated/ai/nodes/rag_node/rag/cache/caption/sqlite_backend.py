"""SQLite 缓存后端

适用场景：
- 本地开发
- 单机部署
- 低并发场景

特点：
- 零依赖（Python 内置）
- 单文件存储
- 不支持高并发写入
"""

import os
import sqlite3
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

from ..base import CaptionCacheBackend, CaptionEntry

logger = logging.getLogger(__name__)


class SQLiteCaptionCache(CaptionCacheBackend):
    """SQLite 缓存后端"""
    
    def __init__(self, db_path: str | Path | None = None):
        """初始化 SQLite 缓存
        
        Args:
            db_path: 数据库文件路径，默认从环境变量读取
        """
        if db_path is None:
            # 从统一配置或环境变量读取
            try:
                from ...cache_config import get_cache_config
                cache_dir = get_cache_config().caption_cache_dir
            except ImportError:
                cache_dir = Path(os.environ.get(
                    "RAG_CAPTION_CACHE_DIR",
                    "./.rag_cache/caption"
                ))
            db_path = cache_dir / "captions.db"
        
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        self._init_db()
        logger.info(f"SQLite Caption 缓存已初始化: {self.db_path}")
    
    def _init_db(self) -> None:
        """初始化数据库表"""
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS captions (
                    content_hash TEXT PRIMARY KEY,
                    caption TEXT NOT NULL,
                    model TEXT DEFAULT 'gpt-5.1-mini',
                    file_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_captions_created 
                ON captions(created_at)
            """)
            conn.commit()
        finally:
            conn.close()
    
    def _get_conn(self) -> sqlite3.Connection:
        """获取数据库连接"""
        return sqlite3.connect(str(self.db_path))
    
    def get(self, content_hash: str) -> Optional[str]:
        """获取缓存"""
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                "SELECT caption FROM captions WHERE content_hash = ?",
                (content_hash,)
            )
            row = cursor.fetchone()
            return row[0] if row else None
        finally:
            conn.close()
    
    def set(
        self,
        content_hash: str,
        caption: str,
        model: str = "gpt-5.1-mini",
        file_path: Optional[str] = None,
    ) -> None:
        """设置缓存"""
        conn = self._get_conn()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO captions 
                (content_hash, caption, model, file_path, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (content_hash, caption, model, file_path)
            )
            conn.commit()
        finally:
            conn.close()
    
    def delete(self, content_hash: str) -> bool:
        """删除缓存"""
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                "DELETE FROM captions WHERE content_hash = ?",
                (content_hash,)
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()
    
    def exists(self, content_hash: str) -> bool:
        """检查缓存是否存在"""
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                "SELECT 1 FROM captions WHERE content_hash = ? LIMIT 1",
                (content_hash,)
            )
            return cursor.fetchone() is not None
        finally:
            conn.close()
    
    def clear(self) -> int:
        """清空所有缓存"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT COUNT(*) FROM captions")
            count = cursor.fetchone()[0]
            conn.execute("DELETE FROM captions")
            conn.commit()
            logger.info(f"已清空 {count} 条缓存")
            return count
        finally:
            conn.close()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        conn = self._get_conn()
        try:
            cursor = conn.execute("SELECT COUNT(*) FROM captions")
            count = cursor.fetchone()[0]
            
            cursor = conn.execute(
                "SELECT SUM(LENGTH(caption)) FROM captions"
            )
            total_size = cursor.fetchone()[0] or 0
            
            # 按模型统计
            cursor = conn.execute(
                "SELECT model, COUNT(*) FROM captions GROUP BY model"
            )
            by_model = {row[0]: row[1] for row in cursor.fetchall()}
            
        finally:
            conn.close()
        
        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
        
        return {
            "backend": "sqlite",
            "count": count,
            "caption_size_mb": round(total_size / (1024 * 1024), 3),
            "db_size_mb": round(db_size / (1024 * 1024), 3),
            "db_path": str(self.db_path),
            "by_model": by_model,
        }
    
    def get_entry(self, content_hash: str) -> Optional[CaptionEntry]:
        """获取完整条目"""
        conn = self._get_conn()
        try:
            cursor = conn.execute(
                """SELECT content_hash, caption, model, file_path, created_at 
                   FROM captions WHERE content_hash = ?""",
                (content_hash,)
            )
            row = cursor.fetchone()
            if row:
                return CaptionEntry(
                    content_hash=row[0],
                    caption=row[1],
                    model=row[2],
                    file_path=row[3],
                    created_at=datetime.fromisoformat(row[4]) if row[4] else None,
                )
            return None
        finally:
            conn.close()
    
    def set_batch(self, entries: list[CaptionEntry]) -> int:
        """批量设置缓存（优化版本）"""
        if not entries:
            return 0
        
        conn = self._get_conn()
        try:
            data = [
                (e.content_hash, e.caption, e.model, e.file_path)
                for e in entries
            ]
            conn.executemany(
                """
                INSERT OR REPLACE INTO captions 
                (content_hash, caption, model, file_path, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                data
            )
            conn.commit()
            return len(entries)
        finally:
            conn.close()


__all__ = ["SQLiteCaptionCache"]

