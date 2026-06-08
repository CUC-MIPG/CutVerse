"""
LangChain 流式配置管理

提供统一的配置接口和版本切换功能
"""

import os
from typing import Dict, Any, Optional
from dataclasses import dataclass

@dataclass
class StreamingConfig:
    """流式配置类"""
    
    # Planner 配置
    planner_mode: str = "langchain"  # "langchain" or "legacy"
    planner_model: str = "gpt-5.2"
    planner_streaming: bool = True
    
    # Actor 配置
    actor_model: str = "gemini-3-flash-preview"
    actor_provider: str = "gemini"
    actor_streaming: bool = True
    
    # 服务器配置
    server_port: int = 8001
    enable_cors: bool = True
    
    # 日志配置
    log_level: str = "info"
    enable_debug_logs: bool = False
    
    # 流式事件配置
    max_event_buffer_size: int = 1000
    event_flush_interval: float = 0.1  # seconds
    
    @classmethod
    def from_env(cls) -> 'StreamingConfig':
        """从环境变量创建配置"""
        return cls(
            planner_mode=os.getenv("PLANNER_MODE", "langchain").lower(),
            planner_model=os.getenv("PLANNER_MODEL", "gpt-4o-mini"),
            planner_streaming=os.getenv("PLANNER_STREAMING", "true").lower() == "true",
            
            actor_model=os.getenv("ACTOR_MODEL", "computer-use-preview"),
            actor_provider=os.getenv("ACTOR_PROVIDER", "openai").lower(),
            actor_streaming=os.getenv("ACTOR_STREAMING", "true").lower() == "true",
            
            server_port=int(os.getenv("PORT", 8001)),
            enable_cors=os.getenv("ENABLE_CORS", "true").lower() == "true",
            
            log_level=os.getenv("LOG_LEVEL", "info").lower(),
            enable_debug_logs=os.getenv("DEBUG_LOGS", "false").lower() == "true",
            
            max_event_buffer_size=int(os.getenv("MAX_EVENT_BUFFER_SIZE", 1000)),
            event_flush_interval=float(os.getenv("EVENT_FLUSH_INTERVAL", 0.1))
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "planner_mode": self.planner_mode,
            "planner_model": self.planner_model,
            "planner_streaming": self.planner_streaming,
            "actor_model": self.actor_model,
            "actor_provider": self.actor_provider,
            "actor_streaming": self.actor_streaming,
            "server_port": self.server_port,
            "enable_cors": self.enable_cors,
            "log_level": self.log_level,
            "enable_debug_logs": self.enable_debug_logs,
            "max_event_buffer_size": self.max_event_buffer_size,
            "event_flush_interval": self.event_flush_interval
        }
    
    def should_use_langchain_planners(self) -> bool:
        """是否使用 LangChain Planners"""
        return self.planner_mode == "langchain"
    
    def should_use_langchain_actors(self) -> bool:
        """是否使用 LangChain Actors"""
        return self.actor_provider in ["openai"] and "computer-use" in self.actor_model
    
    def validate(self) -> tuple[bool, Optional[str]]:
        """验证配置"""
        if self.planner_mode not in ["langchain", "legacy"]:
            return False, f"Invalid planner_mode: {self.planner_mode}"
        
        if self.actor_provider not in ["openai", "anthropic"]:
            return False, f"Invalid actor_provider: {self.actor_provider}"
        
        if self.server_port < 1 or self.server_port > 65535:
            return False, f"Invalid server_port: {self.server_port}"
        
        if self.log_level not in ["debug", "info", "warning", "error"]:
            return False, f"Invalid log_level: {self.log_level}"
        
        return True, None


class ConfigManager:
    """配置管理器"""
    
    def __init__(self):
        self._config = StreamingConfig.from_env()
        self._validate_config()
    
    def _validate_config(self):
        """验证配置"""
        is_valid, error_msg = self._config.validate()
        if not is_valid:
            raise ValueError(f"Invalid configuration: {error_msg}")
    
    @property
    def config(self) -> StreamingConfig:
        """获取当前配置"""
        return self._config
    
    def reload_from_env(self):
        """从环境变量重新加载配置"""
        self._config = StreamingConfig.from_env()
        self._validate_config()
    
    def update_planner_mode(self, mode: str):
        """更新 Planner 模式"""
        if mode not in ["langchain", "legacy"]:
            raise ValueError(f"Invalid planner mode: {mode}")
        
        os.environ["PLANNER_MODE"] = mode
        self._config.planner_mode = mode
    
    def get_planner_factory_kwargs(self) -> Dict[str, Any]:
        """获取 PlannerFactory 的参数"""
        return {
            "model": self._config.planner_model,
            "streaming": self._config.planner_streaming,
            "use_langchain": self._config.should_use_langchain_planners()
        }
    
    def get_actor_kwargs(self) -> Dict[str, Any]:
        """获取 Actor 的参数"""
        return {
            "llm_model": self._config.actor_model,
            "provider": self._config.actor_provider,
            "streaming": self._config.actor_streaming
        }
    
    def get_server_kwargs(self) -> Dict[str, Any]:
        """获取服务器的参数"""
        return {
            "port": self._config.server_port,
            "log_level": self._config.log_level,
            "enable_cors": self._config.enable_cors
        }
    
    def get_runtime_info(self) -> Dict[str, Any]:
        """获取运行时信息"""
        return {
            "config": self._config.to_dict(),
            "environment_variables": {
                "PLANNER_MODE": os.getenv("PLANNER_MODE"),
                "PLANNER_MODEL": os.getenv("PLANNER_MODEL"),
                "ACTOR_MODEL": os.getenv("ACTOR_MODEL"),
                "ACTOR_PROVIDER": os.getenv("ACTOR_PROVIDER"),
                "PORT": os.getenv("PORT")
            },
            "feature_flags": {
                "langchain_planners": self._config.should_use_langchain_planners(),
                "langchain_actors": self._config.should_use_langchain_actors(),
                "streaming_enabled": self._config.planner_streaming and self._config.actor_streaming
            }
        }


# 全局配置管理器实例
config_manager = ConfigManager()


def get_config() -> StreamingConfig:
    """获取当前配置"""
    return config_manager.config


def get_runtime_info() -> Dict[str, Any]:
    """获取运行时信息"""
    return config_manager.get_runtime_info()


def set_planner_mode(mode: str):
    """设置 Planner 模式"""
    config_manager.update_planner_mode(mode)


if __name__ == "__main__":
    # 测试配置管理
    print("=" * 60)
    print("测试 LangChain 流式配置管理")
    print("=" * 60)
    
    try:
        config = get_config()
        print(f"当前配置:")
        for key, value in config.to_dict().items():
            print(f"  {key}: {value}")
        
        print(f"\n运行时信息:")
        runtime_info = get_runtime_info()
        for section, data in runtime_info.items():
            print(f"\n{section}:")
            if isinstance(data, dict):
                for key, value in data.items():
                    print(f"  {key}: {value}")
            else:
                print(f"  {data}")
        
        print(f"\n功能测试:")
        print(f"使用 LangChain Planners: {config.should_use_langchain_planners()}")
        print(f"使用 LangChain Actors: {config.should_use_langchain_actors()}")
        
        # 测试模式切换
        original_mode = config.planner_mode
        print(f"\n模式切换测试:")
        print(f"原始模式: {original_mode}")
        
        try:
            set_planner_mode("legacy")
            print(f"切换后模式: {get_config().planner_mode}")
            
            set_planner_mode("langchain")
            print(f"恢复后模式: {get_config().planner_mode}")
        except Exception as e:
            print(f"模式切换失败: {e}")
        
        print("\n✅ 配置管理测试通过")
        
    except Exception as e:
        print(f"❌ 配置管理测试失败: {e}")
        import traceback
        traceback.print_exc()