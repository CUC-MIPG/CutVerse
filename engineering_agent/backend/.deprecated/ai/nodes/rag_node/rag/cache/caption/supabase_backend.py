"""Supabase 缓存后端

适用场景：
- 小到中规模生产环境
- 需要免费/低成本方案
- 500-2000 并发用户

特点：
- 托管 PostgreSQL
- 免费套餐 500MB
- 支持高并发

环境变量：
- SUPABASE_URL: Supabase 项目 URL
- SUPABASE_KEY: Supabase API Key（anon 或 service_role）

表结构（需在 Supabase 中创建）：
```sql
CREATE TABLE caption_cache (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    content_hash TEXT NOT NULL UNIQUE,
    caption TEXT NOT NULL,
    model TEXT DEFAULT 'gpt-5.1-mini',
    file_path TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_caption_cache_hash ON caption_cache(content_hash);
```
"""

import os
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from ..base import CaptionCacheBackend, CaptionEntry

logger = logging.getLogger(__name__)


class SupabaseCaptionCache(CaptionCacheBackend):
    """Supabase 缓存后端"""
    
    TABLE_NAME = "caption_cache"
    
    def __init__(
        self,
        url: str | None = None,
        key: str | None = None,
    ):
        """初始化 Supabase 缓存
        
        Args:
            url: Supabase 项目 URL
            key: Supabase API Key
        """
        try:
            from supabase import create_client, Client
        except ImportError:
            raise ImportError(
                "使用 Supabase 后端需要安装 supabase 包: "
                "pip install supabase"
            )
        
        self.url = url or os.environ.get("SUPABASE_URL")
        self.key = key or os.environ.get("SUPABASE_KEY")
        
        if not self.url or not self.key:
            raise ValueError(
                "Supabase 配置缺失，请设置环境变量: "
                "SUPABASE_URL, SUPABASE_KEY"
            )
        
        self.client: Client = create_client(self.url, self.key)
        
        # 本地内存缓存（L1）- 减少数据库请求
        self._local_cache: Dict[str, str] = {}
        self._local_cache_max_size = 1000  # 最多缓存 1000 条
        
        logger.info(f"Supabase Caption 缓存已初始化: {self.url[:50]}...")
    
    def _evict_local_cache(self) -> None:
        """清理本地缓存（简单 LRU 策略）"""
        if len(self._local_cache) > self._local_cache_max_size:
            # 简单策略：删除一半
            keys = list(self._local_cache.keys())
            for k in keys[: len(keys) // 2]:
                del self._local_cache[k]
    
    def get(self, content_hash: str) -> Optional[str]:
        """获取缓存"""
        # 1. 先查本地缓存
        if content_hash in self._local_cache:
            return self._local_cache[content_hash]
        
        # 2. 查 Supabase
        try:
            result = self.client.table(self.TABLE_NAME)\
                .select("caption")\
                .eq("content_hash", content_hash)\
                .execute()
            
            if result.data:
                caption = result.data[0]["caption"]
                # 回填本地缓存
                self._local_cache[content_hash] = caption
                self._evict_local_cache()
                return caption
        except Exception as e:
            logger.warning(f"Supabase 查询失败: {e}")
        
        return None
    
    def set(
        self,
        content_hash: str,
        caption: str,
        model: str = "gpt-5.1-mini",
        file_path: Optional[str] = None,
    ) -> None:
        """设置缓存"""
        try:
            self.client.table(self.TABLE_NAME).upsert({
                "content_hash": content_hash,
                "caption": caption,
                "model": model,
                "file_path": file_path,
            }).execute()
            
            # 更新本地缓存
            self._local_cache[content_hash] = caption
            self._evict_local_cache()
            
        except Exception as e:
            logger.error(f"Supabase 写入失败: {e}")
            raise
    
    def delete(self, content_hash: str) -> bool:
        """删除缓存"""
        try:
            result = self.client.table(self.TABLE_NAME)\
                .delete()\
                .eq("content_hash", content_hash)\
                .execute()
            
            # 同步删除本地缓存
            self._local_cache.pop(content_hash, None)
            
            return len(result.data) > 0
        except Exception as e:
            logger.error(f"Supabase 删除失败: {e}")
            return False
    
    def exists(self, content_hash: str) -> bool:
        """检查缓存是否存在"""
        # 先查本地
        if content_hash in self._local_cache:
            return True
        
        try:
            result = self.client.table(self.TABLE_NAME)\
                .select("content_hash")\
                .eq("content_hash", content_hash)\
                .execute()
            return len(result.data) > 0
        except Exception as e:
            logger.warning(f"Supabase 查询失败: {e}")
            return False
    
    def clear(self) -> int:
        """清空所有缓存"""
        try:
            # 先获取数量
            result = self.client.table(self.TABLE_NAME)\
                .select("content_hash", count="exact")\
                .execute()
            count = result.count or 0
            
            # 删除所有数据
            self.client.table(self.TABLE_NAME)\
                .delete()\
                .neq("content_hash", "")\
                .execute()
            
            # 清空本地缓存
            self._local_cache.clear()
            
            logger.info(f"已清空 {count} 条 Supabase 缓存")
            return count
        except Exception as e:
            logger.error(f"Supabase 清空失败: {e}")
            return 0
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        try:
            # 总数
            result = self.client.table(self.TABLE_NAME)\
                .select("*", count="exact")\
                .execute()
            count = result.count or 0
            
            # 按模型统计
            by_model = {}
            model_result = self.client.rpc(
                "count_by_model",  # 需要创建这个函数，或者直接查询
                {}
            ).execute()
            # 如果没有这个函数，就跳过
            
        except Exception as e:
            logger.warning(f"获取 Supabase 统计失败: {e}")
            count = 0
            by_model = {}
        
        return {
            "backend": "supabase",
            "count": count,
            "local_cache_size": len(self._local_cache),
            "url": self.url[:50] + "...",
            "by_model": by_model,
        }
    
    def get_entry(self, content_hash: str) -> Optional[CaptionEntry]:
        """获取完整条目"""
        try:
            result = self.client.table(self.TABLE_NAME)\
                .select("*")\
                .eq("content_hash", content_hash)\
                .execute()
            
            if result.data:
                row = result.data[0]
                return CaptionEntry(
                    content_hash=row["content_hash"],
                    caption=row["caption"],
                    model=row.get("model", "gpt-5.1-mini"),
                    file_path=row.get("file_path"),
                    created_at=datetime.fromisoformat(
                        row["created_at"].replace("Z", "+00:00")
                    ) if row.get("created_at") else None,
                )
        except Exception as e:
            logger.warning(f"Supabase 查询失败: {e}")
        
        return None
    
    def set_batch(self, entries: list[CaptionEntry]) -> int:
        """批量设置缓存"""
        if not entries:
            return 0
        
        try:
            data = [
                {
                    "content_hash": e.content_hash,
                    "caption": e.caption,
                    "model": e.model,
                    "file_path": e.file_path,
                }
                for e in entries
            ]
            
            self.client.table(self.TABLE_NAME).upsert(data).execute()
            
            # 更新本地缓存
            for e in entries:
                self._local_cache[e.content_hash] = e.caption
            self._evict_local_cache()
            
            return len(entries)
        except Exception as e:
            logger.error(f"Supabase 批量写入失败: {e}")
            return 0


__all__ = ["SupabaseCaptionCache"]

