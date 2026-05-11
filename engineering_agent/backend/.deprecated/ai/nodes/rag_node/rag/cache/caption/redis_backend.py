"""Redis 缓存后端

适用场景：
- 高并发生产环境
- 分布式部署
- 需要极低延迟

特点：
- 内存存储，极快（~1ms）
- 支持 10万+ QPS
- 支持 TTL 自动过期
- 天然支持分布式

环境变量：
- REDIS_URL: Redis 连接 URL（优先）
- 或者分开配置：
  - REDIS_HOST: 主机地址
  - REDIS_PORT: 端口（默认 6379）
  - REDIS_PASSWORD: 密码（可选）
  - REDIS_DB: 数据库编号（默认 0）

数据结构：
- Key: caption:{content_hash}
- Value: JSON {"caption": "...", "model": "...", "file_path": "...", "created_at": "..."}
- TTL: 30 天（可配置）
"""

import os
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from ..base import CaptionCacheBackend, CaptionEntry

logger = logging.getLogger(__name__)


class RedisCaptionCache(CaptionCacheBackend):
    """Redis 缓存后端"""
    
    KEY_PREFIX = "caption:"
    DEFAULT_TTL = 30 * 24 * 60 * 60  # 30 天
    
    def __init__(
        self,
        url: str | None = None,
        host: str | None = None,
        port: int | None = None,
        password: str | None = None,
        db: int | None = None,
        ttl: int | None = None,
    ):
        """初始化 Redis 缓存
        
        Args:
            url: Redis URL（优先）
            host: Redis 主机
            port: Redis 端口
            password: Redis 密码
            db: 数据库编号
            ttl: 缓存过期时间（秒）
        """
        try:
            import redis
        except ImportError:
            raise ImportError(
                "使用 Redis 后端需要安装 redis 包: "
                "pip install redis"
            )
        
        # 优先使用 URL
        url = url or os.environ.get("REDIS_URL")
        
        if url:
            self.client = redis.from_url(url, decode_responses=True)
        else:
            host = host or os.environ.get("REDIS_HOST", "localhost")
            port = port or int(os.environ.get("REDIS_PORT", "6379"))
            password = password or os.environ.get("REDIS_PASSWORD")
            db = db or int(os.environ.get("REDIS_DB", "0"))
            
            self.client = redis.Redis(
                host=host,
                port=port,
                password=password,
                db=db,
                decode_responses=True,
            )
        
        self.ttl = ttl or int(os.environ.get("REDIS_CAPTION_TTL", str(self.DEFAULT_TTL)))
        
        # 测试连接
        try:
            self.client.ping()
            logger.info(f"Redis Caption 缓存已初始化 (TTL={self.ttl}s)")
        except Exception as e:
            raise ConnectionError(f"无法连接到 Redis: {e}")
    
    def _key(self, content_hash: str) -> str:
        """生成 Redis key"""
        return f"{self.KEY_PREFIX}{content_hash}"
    
    def get(self, content_hash: str) -> Optional[str]:
        """获取缓存"""
        try:
            data = self.client.get(self._key(content_hash))
            if data:
                obj = json.loads(data)
                return obj.get("caption")
        except Exception as e:
            logger.warning(f"Redis 读取失败: {e}")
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
            data = {
                "caption": caption,
                "model": model,
                "file_path": file_path,
                "created_at": datetime.now().isoformat(),
            }
            self.client.setex(
                self._key(content_hash),
                self.ttl,
                json.dumps(data, ensure_ascii=False),
            )
        except Exception as e:
            logger.error(f"Redis 写入失败: {e}")
            raise
    
    def delete(self, content_hash: str) -> bool:
        """删除缓存"""
        try:
            return self.client.delete(self._key(content_hash)) > 0
        except Exception as e:
            logger.error(f"Redis 删除失败: {e}")
            return False
    
    def exists(self, content_hash: str) -> bool:
        """检查缓存是否存在"""
        try:
            return self.client.exists(self._key(content_hash)) > 0
        except Exception as e:
            logger.warning(f"Redis 查询失败: {e}")
            return False
    
    def clear(self) -> int:
        """清空所有缓存"""
        try:
            pattern = f"{self.KEY_PREFIX}*"
            keys = list(self.client.scan_iter(pattern))
            if keys:
                count = self.client.delete(*keys)
                logger.info(f"已清空 {count} 条 Redis 缓存")
                return count
            return 0
        except Exception as e:
            logger.error(f"Redis 清空失败: {e}")
            return 0
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        try:
            pattern = f"{self.KEY_PREFIX}*"
            keys = list(self.client.scan_iter(pattern))
            count = len(keys)
            
            # 统计内存使用（采样）
            memory_usage = 0
            sample_size = min(100, count)
            if sample_size > 0:
                import random
                sample_keys = random.sample(keys, sample_size) if count > sample_size else keys
                for key in sample_keys:
                    try:
                        memory_usage += self.client.memory_usage(key) or 0
                    except Exception:
                        pass
                if count > sample_size:
                    memory_usage = memory_usage * count // sample_size
            
            # Redis 服务器信息
            info = self.client.info("memory")
            
        except Exception as e:
            logger.warning(f"获取 Redis 统计失败: {e}")
            count = 0
            memory_usage = 0
            info = {}
        
        return {
            "backend": "redis",
            "count": count,
            "estimated_size_mb": round(memory_usage / (1024 * 1024), 3),
            "ttl_seconds": self.ttl,
            "redis_memory_mb": round(info.get("used_memory", 0) / (1024 * 1024), 2),
        }
    
    def get_entry(self, content_hash: str) -> Optional[CaptionEntry]:
        """获取完整条目"""
        try:
            data = self.client.get(self._key(content_hash))
            if data:
                obj = json.loads(data)
                return CaptionEntry(
                    content_hash=content_hash,
                    caption=obj.get("caption", ""),
                    model=obj.get("model", "gpt-5.1-mini"),
                    file_path=obj.get("file_path"),
                    created_at=datetime.fromisoformat(obj["created_at"])
                        if obj.get("created_at") else None,
                )
        except Exception as e:
            logger.warning(f"Redis 读取失败: {e}")
        return None
    
    def set_batch(self, entries: list[CaptionEntry]) -> int:
        """批量设置缓存"""
        if not entries:
            return 0
        
        try:
            pipe = self.client.pipeline()
            for e in entries:
                data = {
                    "caption": e.caption,
                    "model": e.model,
                    "file_path": e.file_path,
                    "created_at": datetime.now().isoformat(),
                }
                pipe.setex(
                    self._key(e.content_hash),
                    self.ttl,
                    json.dumps(data, ensure_ascii=False),
                )
            pipe.execute()
            return len(entries)
        except Exception as e:
            logger.error(f"Redis 批量写入失败: {e}")
            return 0


__all__ = ["RedisCaptionCache"]

