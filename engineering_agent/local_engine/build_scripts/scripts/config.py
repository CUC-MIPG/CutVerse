"""
构建配置
"""
from pathlib import Path

# 版本号
VERSION = "1.0.0"

# 基础目录 (local_engine 目录)
# config.py 现在在 build/scripts/ 中，所以需要往上两级
BASE_DIR = Path(__file__).parent.parent.parent

# 目录配置
BUILD_DIR = BASE_DIR / "build"
DIST_DIR = BASE_DIR / ".dist"
OUTPUT_DIR = BASE_DIR / ".release"

# 构建入口文件目录
ENTRIES_DIR = BASE_DIR / "build" / "entries"
SPECS_DIR = BASE_DIR / "build" / "specs"

# Local Engine 配置
LOCAL_ENGINE_ENTRY = "main.py"  # 在 BASE_DIR 根目录
LOCAL_ENGINE_OUTPUT = "local_engine.exe"
LOCAL_ENGINE_PORT = 8324

# 截图目标尺寸
SCREENSHOT_TARGET_WIDTH = 1920
SCREENSHOT_TARGET_HEIGHT = 1080

