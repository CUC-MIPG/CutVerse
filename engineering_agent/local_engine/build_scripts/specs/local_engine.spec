# -*- mode: python ; coding: utf-8 -*-
"""
Local Engine PyInstaller Spec File
用于打包 Local Engine 服务

使用方法:
    pyinstaller --clean --noconfirm local_engine.spec

输出:
    dist/local_engine/local_engine.exe
"""

from PyInstaller.utils.hooks import collect_all, collect_submodules, collect_data_files
import sys
import os

# 获取当前目录 (spec 文件在 build/specs/ 中)
SPEC_DIR = os.path.dirname(os.path.abspath(SPEC))
# local_engine 根目录 (往上两级)
ROOT_DIR = os.path.dirname(os.path.dirname(SPEC_DIR))

# ============================================================
# 隐藏导入 - 运行时动态导入的模块
# ============================================================

hiddenimports = [
    # ==================== Controllers ====================
    'controllers',
    'controllers.excel',
    'controllers.excel.controller',
    'controllers.excel.excel_executor',
    'controllers.excel.excel_executor.api',
    'controllers.excel.excel_executor.core',
    'controllers.excel.excel_executor.core.executor',
    'controllers.excel.excel_executor.core.llm_client',
    'controllers.excel.excel_executor.text_based',
    'controllers.excel.preliminary_engineering_calculations',
    'controllers.excel.preliminary_engineering_calculations.api',
    
    'controllers.autocad',
    'controllers.autocad.autocad_controller',
    'controllers.autocad.api',
    'controllers.autocad.drawing_exporter',
    'controllers.autocad.drawing_replicator',
    
    'controllers.computer_use',
    'controllers.computer_use.computer_use_controller',
    # Legacy router removed (use api/v1/computer.py)
    
    'controllers.browser_use',
    'controllers.browser_use.browser_use_controller',
    'controllers.browser_use.browser_launcher',
    'controllers.browser_use.cdp_client',
    # Legacy router removed (use api/v1/browser.py)
    
    'controllers.browser_use_playwright',
    'controllers.browser_use_playwright.browser_executor',
    'controllers.browser_use_playwright.browser_launcher',
    'controllers.browser_use_playwright.page_state',
    'controllers.browser_use_playwright.api',
    
    'controllers.code',
    'controllers.code.code_controller',
    
    # ==================== Core ====================
    'local_engine_core',
    'local_engine_core.base_controller',
    'local_engine_core.controller_registry',
    'local_engine_core.models',
    
    'controller_api',
    'controller_api.routes',
    
    'cua_request_router',
    'routes',
    
    # ==================== Uvicorn ====================
    'uvicorn',
    'uvicorn.main',
    'uvicorn.config',
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.loops.asyncio',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.http.h11_impl',
    'uvicorn.protocols.http.httptools_impl',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.protocols.websockets.websockets_impl',
    'uvicorn.protocols.websockets.wsproto_impl',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    'uvicorn.lifespan.off',
    
    # ==================== FastAPI / Starlette ====================
    'fastapi',
    'fastapi.applications',
    'fastapi.routing',
    'fastapi.params',
    'fastapi.middleware',
    'fastapi.middleware.cors',
    'fastapi.responses',
    'fastapi.exceptions',
    
    'starlette',
    'starlette.applications',
    'starlette.routing',
    'starlette.middleware',
    'starlette.middleware.cors',
    'starlette.responses',
    'starlette.requests',
    'starlette.websockets',
    'starlette.exceptions',
    
    # ==================== Pydantic ====================
    'pydantic',
    'pydantic.main',
    'pydantic.fields',
    'pydantic.types',
    'pydantic_core',
    'pydantic_core._pydantic_core',
    
    # ==================== CUA ====================
    'computer',
    'computer.computer',
    'computer.interface',
    'computer.interface.generic',
    
    'cua_agent',
    
    # ==================== Windows / COM ====================
    'win32com',
    'win32com.client',
    'win32com.client.dynamic',
    'win32com.client.gencache',
    'win32api',
    'win32gui',
    'win32con',
    'win32process',
    'pythoncom',
    'pywintypes',
    
    # ==================== 工具库 ====================
    'PIL',
    'PIL.Image',
    'PIL.ImageGrab',
    
    'httpx',
    'httpcore',
    'anyio',
    'sniffio',
    'h11',
    'httptools',
    'websockets',
    'websockets.client',
    'websockets.exceptions',
    'wsproto',
    'aiohttp',
    
    # Playwright (注意：不需要浏览器驱动，使用 connect_over_cdp)
    'playwright',
    'playwright.async_api',
    'playwright.sync_api',
    'playwright._impl',
    'playwright._impl._api_types',
    'playwright._impl._browser',
    'playwright._impl._browser_context',
    'playwright._impl._page',
    'playwright._impl._connection',
    'playwright._impl._transport',
    'greenlet',
    'pyee',
    
    'click',
    'typing_extensions',
    'annotated_types',
    
    # ==================== 标准库补充 ====================
    'asyncio',
    'json',
    'logging',
    'logging.handlers',
    'multiprocessing',
    'concurrent.futures',
    'email.mime',
    'email.mime.text',
]

# 收集子模块
hiddenimports += collect_submodules('computer')
hiddenimports += collect_submodules('cua_agent')
hiddenimports += collect_submodules('uvicorn')
hiddenimports += collect_submodules('fastapi')
hiddenimports += collect_submodules('starlette')
hiddenimports += collect_submodules('pydantic')
hiddenimports += collect_submodules('win32com')

# ============================================================
# 数据文件
# ============================================================

datas = [
    # 配置文件
    ('config', 'config'),
    
    # Controllers 中的模板文件 (如果有)
    # ('controllers/excel/excel_executor/templates', 'controllers/excel/excel_executor/templates'),
]

# 收集包的数据文件
try:
    datas += collect_data_files('pydantic')
except Exception:
    pass

try:
    datas += collect_data_files('starlette')
except Exception:
    pass

# ============================================================
# 二进制文件
# ============================================================

binaries = []

# ============================================================
# 排除的模块 (减小体积)
# ============================================================

excludes = [
    'tkinter',
    'tk',
    '_tkinter',
    'matplotlib',
    'numpy.tests',
    'scipy',
    'pandas',
    'IPython',
    'jupyter',
    'notebook',
    'pytest',
    'unittest',
    'doctest',
    'pdb',
    'lib2to3',
    'xmlrpc',
    'curses',
]

# ============================================================
# Analysis
# ============================================================

a = Analysis(
    [os.path.join(ROOT_DIR, 'main.py')],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

# ============================================================
# PYZ - Python 字节码归档
# ============================================================

pyz = PYZ(a.pure)

# ============================================================
# EXE - 可执行文件
# ============================================================

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='local_engine',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 无控制台窗口 (后台服务)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon='icon.ico',  # 取消注释并提供图标文件
    version_file=None,  # 可以添加版本信息文件
)

# ============================================================
# 如果需要目录模式 (多文件，启动更快)，使用以下配置:
# ============================================================
#
# exe = EXE(
#     pyz,
#     a.scripts,
#     [],
#     exclude_binaries=True,  # 目录模式
#     name='local_engine',
#     debug=False,
#     bootloader_ignore_signals=False,
#     strip=False,
#     upx=True,
#     console=False,
# )
#
# coll = COLLECT(
#     exe,
#     a.binaries,
#     a.datas,
#     strip=False,
#     upx=True,
#     upx_exclude=[],
#     name='local_engine',
# )


