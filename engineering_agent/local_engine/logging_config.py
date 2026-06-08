"""
UseIt Local Engine - 日志配置模块

提供统一的日志配置，支持:
- 控制台输出
- 文件输出 (滚动日志)
- 结构化日志格式
- 不同级别的日志

使用方法:
    from logging_config import setup_logging, get_logger
    
    # 在应用启动时调用
    setup_logging()
    
    # 获取日志器
    logger = get_logger(__name__)
    logger.info("Hello World")

环境变量:
    LOG_LEVEL: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    LOG_DIR: 日志目录路径
    LOG_MAX_SIZE: 单个日志文件最大大小 (MB)
    LOG_BACKUP_COUNT: 保留的日志文件数量
"""

import os
import sys
import logging
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from pathlib import Path
from datetime import datetime
from typing import Optional

# ============================================================
# 配置常量
# ============================================================

DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_DIR = "./.logs"
DEFAULT_MAX_SIZE_MB = 10  # 单个日志文件最大 10MB
DEFAULT_BACKUP_COUNT = 5  # 保留 5 个备份

# 日志格式
CONSOLE_FORMAT = "[%(asctime)s] %(levelname)-8s %(name)s - %(message)s"
FILE_FORMAT = "[%(asctime)s] %(levelname)-8s [%(name)s:%(lineno)d] - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# ============================================================
# 全局变量
# ============================================================

_logging_initialized = False
_log_dir: Optional[Path] = None

# ============================================================
# 颜色支持 (控制台)
# ============================================================

class ColoredFormatter(logging.Formatter):
    """支持颜色的日志格式化器 (仅控制台)"""
    
    # ANSI 颜色代码
    COLORS = {
        'DEBUG': '\033[36m',     # 青色
        'INFO': '\033[32m',      # 绿色
        'WARNING': '\033[33m',   # 黄色
        'ERROR': '\033[31m',     # 红色
        'CRITICAL': '\033[35m',  # 紫色
    }
    RESET = '\033[0m'
    
    def __init__(self, fmt: str, datefmt: str = None, use_colors: bool = True):
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors and self._supports_color()
    
    def _supports_color(self) -> bool:
        """检查终端是否支持颜色"""
        # Windows 10+ 支持 ANSI
        if sys.platform == 'win32':
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                # 启用 ANSI 支持
                kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
                return True
            except Exception:
                return False
        # Unix 系统通常支持
        return hasattr(sys.stdout, 'isatty') and sys.stdout.isatty()
    
    def format(self, record: logging.LogRecord) -> str:
        if self.use_colors and record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.RESET}"
        return super().format(record)

# ============================================================
# 主要函数
# ============================================================

def setup_logging(
    log_level: Optional[str] = None,
    log_dir: Optional[str] = None,
    app_name: str = "local_engine",
    max_size_mb: Optional[int] = None,
    backup_count: Optional[int] = None,
    enable_console: bool = True,
    enable_file: bool = True,
) -> None:
    """
    配置日志系统
    
    Args:
        log_level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: 日志目录路径
        app_name: 应用名称 (用于日志文件名)
        max_size_mb: 单个日志文件最大大小 (MB)
        backup_count: 保留的备份文件数量
        enable_console: 是否启用控制台输出
        enable_file: 是否启用文件输出
    """
    global _logging_initialized, _log_dir
    
    if _logging_initialized:
        return
    
    # 从环境变量读取配置
    level_str = log_level or os.environ.get('LOG_LEVEL', DEFAULT_LOG_LEVEL)
    log_dir_path = Path(log_dir or os.environ.get('LOG_DIR', DEFAULT_LOG_DIR))
    max_bytes = (max_size_mb or int(os.environ.get('LOG_MAX_SIZE', DEFAULT_MAX_SIZE_MB))) * 1024 * 1024
    backup = backup_count or int(os.environ.get('LOG_BACKUP_COUNT', DEFAULT_BACKUP_COUNT))
    
    # 解析日志级别
    level = getattr(logging, level_str.upper(), logging.INFO)
    
    # 创建日志目录
    log_dir_path.mkdir(parents=True, exist_ok=True)
    _log_dir = log_dir_path
    
    # 获取根日志器
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # 清除已有的处理器
    root_logger.handlers.clear()
    
    # 控制台处理器
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(ColoredFormatter(CONSOLE_FORMAT, DATE_FORMAT))
        root_logger.addHandler(console_handler)
    
    # 文件处理器
    if enable_file:
        # 主日志文件 (滚动)
        log_file = log_dir_path / f"{app_name}.log"
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(logging.Formatter(FILE_FORMAT, DATE_FORMAT))
        root_logger.addHandler(file_handler)
        
        # 错误日志文件 (单独记录 ERROR 及以上)
        error_log_file = log_dir_path / f"{app_name}_error.log"
        error_handler = RotatingFileHandler(
            error_log_file,
            maxBytes=max_bytes,
            backupCount=backup,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(logging.Formatter(FILE_FORMAT, DATE_FORMAT))
        root_logger.addHandler(error_handler)
    
    # 降低第三方库的日志级别
    noisy_loggers = [
        'uvicorn.access',
        'uvicorn.error',
        'httpx',
        'httpcore',
        'asyncio',
        'websockets',
        'PIL',
    ]
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    
    _logging_initialized = True
    
    # 记录初始化信息
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info(f"  Logging initialized")
    logger.info(f"  Level: {level_str}")
    logger.info(f"  Log dir: {log_dir_path.absolute()}")
    logger.info("=" * 50)

def get_logger(name: str) -> logging.Logger:
    """
    获取日志器
    
    Args:
        name: 日志器名称 (通常使用 __name__)
    
    Returns:
        logging.Logger 实例
    """
    return logging.getLogger(name)

def get_log_dir() -> Optional[Path]:
    """获取日志目录路径"""
    return _log_dir

# ============================================================
# 便捷函数
# ============================================================

def log_exception(logger: logging.Logger, message: str, exc: Exception) -> None:
    """
    记录异常信息
    
    Args:
        logger: 日志器
        message: 错误消息
        exc: 异常对象
    """
    logger.error(f"{message}: {exc}", exc_info=True)

def log_request(logger: logging.Logger, method: str, path: str, status: int, duration_ms: float) -> None:
    """
    记录 HTTP 请求
    
    Args:
        logger: 日志器
        method: HTTP 方法
        path: 请求路径
        status: 响应状态码
        duration_ms: 请求耗时 (毫秒)
    """
    level = logging.INFO if status < 400 else logging.WARNING if status < 500 else logging.ERROR
    logger.log(level, f"{method} {path} - {status} ({duration_ms:.1f}ms)")

# ============================================================
# 测试
# ============================================================

if __name__ == '__main__':
    # 测试日志配置
    setup_logging(log_level='DEBUG', app_name='test')
    
    logger = get_logger(__name__)
    
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    logger.critical("This is a critical message")
    
    try:
        raise ValueError("Test exception")
    except Exception as e:
        log_exception(logger, "Caught an exception", e)
    
    print(f"\nLog directory: {get_log_dir()}")


