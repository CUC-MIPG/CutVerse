from supabase import create_client, Client
from typing import Optional
import logging
import os
import time

logger = logging.getLogger(__name__)


class SupabaseManager:
    """Supabase 客户端管理器 - 单例模式管理数据库连接"""
    
    _client: Optional[Client] = None
    _connection_stats = {
        "queries_count": 0,
        "last_query_time": None,
        "errors_count": 0,
        "init_time": None
    }
    
    @classmethod
    def initialize(cls):
        """从环境变量初始化 Supabase 客户端 (生产环境推荐)
        
        环境变量:
            SUPABASE_URL: Supabase 项目 URL
            SUPABASE_SERVICE_ROLE_KEY: Supabase service role key
        """
        try:
            url = os.environ['SUPABASE_URL']
            key = os.environ['SUPABASE_SERVICE_ROLE_KEY']
            cls._client = create_client(url, key)
            cls._connection_stats["init_time"] = time.time()
            logger.info("Supabase client initialized from environment variables")
        except KeyError as e:
            cls._connection_stats["errors_count"] += 1
            logger.error(f"Missing required environment variable: {e}")
            raise ValueError(f"Missing required environment variable: {e}")
        except Exception as e:
            cls._connection_stats["errors_count"] += 1
            logger.error(f"Failed to initialize Supabase client: {e}")
            raise
    
    @classmethod
    def initialize_from_config(cls, config: dict):
        """从配置字典初始化 Supabase 客户端 (已废弃，请使用 initialize())
        
        Args:
            config: 包含 SUPABASE_URL 和 SUPABASE_SERVICE_ROLE_KEY 的配置字典
        """
        try:
            url = config['SUPABASE_URL']
            key = config['SUPABASE_SERVICE_ROLE_KEY']
            cls._client = create_client(url, key)
            cls._connection_stats["init_time"] = time.time()
            logger.info("Supabase client initialized successfully")
        except KeyError as e:
            cls._connection_stats["errors_count"] += 1
            logger.error(f"Missing required Supabase configuration: {e}")
            raise ValueError(f"Missing required Supabase configuration: {e}")
        except Exception as e:
            cls._connection_stats["errors_count"] += 1
            logger.error(f"Failed to initialize Supabase client: {e}")
            raise
    
    @classmethod
    def get_client(cls) -> Client:
        """获取 Supabase 客户端实例
        
        Returns:
            Client: Supabase 客户端实例
            
        Raises:
            RuntimeError: 如果客户端未初始化
        """
        if cls._client is None:
            raise RuntimeError("Supabase client not initialized. Call initialize_from_config() first.")
        cls._connection_stats["queries_count"] += 1
        cls._connection_stats["last_query_time"] = time.time()
        return cls._client
    
    @classmethod
    def is_initialized(cls) -> bool:
        """检查 Supabase 客户端是否已初始化
        
        Returns:
            bool: 如果已初始化返回 True，否则返回 False
        """
        return cls._client is not None
    
    @classmethod
    def get_connection_stats(cls) -> dict:
        """获取连接统计信息
        
        Returns:
            dict: 包含连接统计信息的字典
        """
        stats = cls._connection_stats.copy()
        if stats["init_time"]:
            stats["uptime_seconds"] = time.time() - stats["init_time"]
        if stats["last_query_time"]:
            stats["time_since_last_query"] = time.time() - stats["last_query_time"]
        return stats
    
    @classmethod
    def reset_stats(cls):
        """重置连接统计"""
        cls._connection_stats.update({
            "queries_count": 0,
            "last_query_time": None,
            "errors_count": 0
        })
        logger.info("Supabase connection stats reset")
    
    @classmethod
    def health_check(cls) -> dict:
        """执行健康检查
        
        Returns:
            dict: 健康检查结果
        """
        health_status = {
            "client_initialized": cls.is_initialized(),
            "timestamp": time.time()
        }
        
        if cls.is_initialized():
            try:
                # 执行简单查询测试连接
                client = cls._client
                # 注意：这里不调用 get_client() 来避免增加统计计数
                response = client.table("workflows").select("id").limit(1).execute()
                health_status["database_accessible"] = True
                health_status["test_query_success"] = True
            except Exception as e:
                health_status["database_accessible"] = False
                health_status["test_query_success"] = False
                health_status["error"] = str(e)
                cls._connection_stats["errors_count"] += 1
                logger.warning(f"Health check failed: {e}")
        else:
            health_status["database_accessible"] = False
            health_status["test_query_success"] = False
            health_status["error"] = "Client not initialized"
        
        return health_status