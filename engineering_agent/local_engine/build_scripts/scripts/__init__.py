"""
UseIt Services Build Scripts
模块化的打包和部署工具
"""

from .config import VERSION, DIST_DIR, BUILD_DIR, OUTPUT_DIR
from .config import LOCAL_ENGINE_ENTRY, LOCAL_ENGINE_OUTPUT, LOCAL_ENGINE_PORT

__all__ = [
    'VERSION',
    'DIST_DIR', 'BUILD_DIR', 'OUTPUT_DIR',
    'LOCAL_ENGINE_ENTRY', 'LOCAL_ENGINE_OUTPUT', 'LOCAL_ENGINE_PORT',
]

