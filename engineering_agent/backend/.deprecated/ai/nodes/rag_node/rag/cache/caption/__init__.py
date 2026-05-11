"""Caption 缓存模块

支持后端：
- sqlite: 本地 SQLite
- supabase: Supabase PostgreSQL
- redis: Redis
"""

from .sqlite_backend import SQLiteCaptionCache
from .supabase_backend import SupabaseCaptionCache
from .redis_backend import RedisCaptionCache

__all__ = [
    "SQLiteCaptionCache",
    "SupabaseCaptionCache", 
    "RedisCaptionCache",
]

