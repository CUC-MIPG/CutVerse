"""
Nuitka 打包函数
"""
import sys
import subprocess
from pathlib import Path

from .config import (
    VERSION, DIST_DIR, BASE_DIR,
    LOCAL_ENGINE_ENTRY, LOCAL_ENGINE_OUTPUT,
)
from .utils import print_header, print_step, _ok, _warn, find_openssl_dlls, module_exists


def build_local_engine_nuitka(msvc: str | None = None):
    """使用 Nuitka 打包 Local Engine"""
    print_header("Building Local Engine with Nuitka")
    
    output_dir = DIST_DIR / "local_engine"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    cmd = [
        sys.executable, '-m', 'nuitka',
        '--standalone',
        '--assume-yes-for-downloads',
        '--windows-console-mode=force',
        '--windows-company-name=UseIt',
        '--windows-product-name=UseIt Local Engine',
        f'--windows-file-version={VERSION}',
        f'--windows-product-version={VERSION}',
        
        # 核心包（项目实际目录结构）
        '--include-package=api',
        '--include-package=api.v1',
        '--include-package=core',
        '--include-package=controllers',
        '--include-package=shared',
        
        # Web 框架
        '--include-package=uvicorn',
        '--include-package=uvicorn.logging',
        '--include-package=uvicorn.loops',
        '--include-package=uvicorn.loops.auto',
        '--include-package=uvicorn.protocols',
        '--include-package=uvicorn.protocols.http',
        '--include-package=uvicorn.protocols.http.auto',
        '--include-package=uvicorn.protocols.websockets',
        '--include-package=uvicorn.protocols.websockets.auto',
        '--include-package=uvicorn.lifespan',
        '--include-package=uvicorn.lifespan.on',
        '--include-package=fastapi',
        '--include-package=starlette',
        '--include-package=pydantic',
        '--include-package=pydantic_core',
        
        # 桌面自动化 (win_executor)
        '--include-package=pynput',
        '--include-package=pynput.keyboard',
        '--include-package=pynput.mouse',
        '--include-package=pyautogui',
        '--include-package=mss',
        
        # 工具库
        '--include-package=PIL',
        '--include-package=win32com',
        '--include-package=win32api',
        '--include-package=win32con',
        '--include-package=win32gui',
        '--include-package=pythoncom',
        '--include-package=pywintypes',

        "--nofollow-import-to=google.genai",
        "--nofollow-import-to=google.genai.types",
        "--nofollow-import-to=google.generativeai",  # 完整包名，以防万一
        # 可选：如果还有其他大包也一起排除
        # "--nofollow-import-to=torch,numpy,scipy",
        
        # Python 核心模块
        '--include-package=ctypes',
        '--include-package=ctypes.wintypes',
        '--include-module=_ctypes',
        
        # 数据文件
        '--include-data-dir=config=config',
        
        # 日志配置模块
        '--include-module=logging_config',
        
        # 输出
        f'--output-dir={output_dir}',
        f'--output-filename={LOCAL_ENGINE_OUTPUT}',
        
        # 优化
        '--lto=no',
        '--jobs=12',
        
        LOCAL_ENGINE_ENTRY
    ]
    
    # 添加 OpenSSL DLLs
    libssl, libcrypto = find_openssl_dlls()
    if libssl and libcrypto:
        print(f"  [i] Found OpenSSL DLLs:")
        print(f"      libssl:   {libssl}")
        print(f"      libcrypto: {libcrypto}")
        ssl_name = Path(libssl).name
        crypto_name = Path(libcrypto).name
        #让nuitka自己处理DLL的包含
        # cmd.insert(-1, f'--include-data-files={libssl}={ssl_name}')
        # cmd.insert(-1, f'--include-data-files={libcrypto}={crypto_name}')
    else:
        print("  [!] WARNING: OpenSSL DLLs not found!")

    # 可选依赖
    if module_exists("cua_agent"):
        cmd.insert(-1, '--include-package=cua_agent')

    # 指定 MSVC
    if msvc:
        cmd.insert(3, f"--msvc={msvc}")
    
    # 添加图标
    icon_path = Path("icon.ico")
    if icon_path.exists():
        cmd.insert(-1, f'--windows-icon-from-ico={icon_path}')
    
    print(f"Running Nuitka...")
    print(f"  Entry: {LOCAL_ENGINE_ENTRY}")
    print(f"  Output: {output_dir / LOCAL_ENGINE_OUTPUT}")
    print(f"  This may take 10-30 minutes...")
    
    # 在 local_engine 根目录运行
    result = subprocess.run(cmd, cwd=BASE_DIR)
    
    if result.returncode != 0:
        raise Exception("Local Engine build failed!")
    
    print(_ok(f"Local Engine built: {output_dir / LOCAL_ENGINE_OUTPUT}"))
