#!/usr/bin/env python
"""
UseIt Local Engine - 打包脚本

使用方法:
    python build_nuitka.py              # 打包 Local Engine (Nuitka，推荐)
    python build_nuitka.py --pyinstaller # 使用 PyInstaller 快速打包（用于测试）
    python build_nuitka.py --deploy     # 打包并部署到 frontend
    python build_nuitka.py --clean      # 清理构建目录

依赖:
    pip install nuitka      # Nuitka 打包（推荐，编译成原生代码）
    pip install pyinstaller # PyInstaller 快速打包（用于测试）
"""
import sys
import subprocess
import argparse
from pathlib import Path

from scripts.config import VERSION, DIST_DIR, BUILD_DIR, BASE_DIR, SPECS_DIR, LOCAL_ENGINE_OUTPUT
from scripts.utils import print_header, print_step, _ok, _warn, _info, _fail, clean_build
from scripts.checks import check_nuitka, check_pyinstaller, check_compiler
from scripts.nuitka_builder import build_local_engine_nuitka
from scripts.deployer import deploy_to_electron
from scripts.release import create_release


def build_local_engine_pyinstaller(onefile: bool = True, console: bool = True) -> bool:
    """
    使用 PyInstaller 快速打包 Local Engine
    
    Args:
        onefile: 是否打包成单文件 (默认 True)
        console: 是否显示控制台窗口 (默认 True，方便调试)
    
    Returns:
        是否成功
    """
    print_step("Building Local Engine with PyInstaller...")
    
    spec_file = SPECS_DIR / "local_engine.spec"
    
    if spec_file.exists():
        # 使用现有的 spec 文件
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean", "--noconfirm",
            f"--distpath={DIST_DIR / 'pyinstaller'}",
            f"--workpath={BUILD_DIR / 'pyinstaller'}",
            str(spec_file)
        ]
    else:
        # 直接使用命令行参数
        entry_file = BASE_DIR / "main.py"
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean", "--noconfirm",
            "--name", "local_engine",
            f"--distpath={DIST_DIR / 'pyinstaller'}",
            f"--workpath={BUILD_DIR / 'pyinstaller'}",
        ]
        
        if onefile:
            cmd.append("--onefile")
        else:
            cmd.append("--onedir")
        
        if console:
            cmd.append("--console")
        else:
            cmd.append("--windowed")
        
        # 添加隐藏导入
        hidden_imports = [
            # Web 框架
            "uvicorn", "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto",
            "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
            "uvicorn.lifespan", "uvicorn.lifespan.on", "uvicorn.lifespan.off",
            "fastapi", "starlette", "pydantic", "pydantic_core",
            # 桌面自动化
            "pynput", "pynput.keyboard", "pynput.mouse",
            "pynput.keyboard._win32", "pynput.mouse._win32",
            "PIL", "PIL.Image", "PIL.ImageGrab",
            "mss", "mss.windows",
            "pyautogui", "pyscreeze",
            # HTTP
            "httpx", "httpcore", "anyio", "sniffio", "h11",
            # Windows
            "win32com", "win32com.client", "win32api", "win32gui", "win32con",
            "pythoncom", "pywintypes",
            # 项目模块
            "controllers", "controllers.excel", "controllers.computer_use",
            "controllers.computer_use.win_executor",
            "controllers.computer_use.win_executor.handlers",
            "local_engine_core", "controller_api", "api_routes",
            "routes", "cua_request_router", "useit_shared",
        ]
        for imp in hidden_imports:
            cmd.extend(["--hidden-import", imp])
        
        # 添加数据目录（如果存在）
        config_dir = BASE_DIR / "config"
        if config_dir.exists():
            cmd.extend(["--add-data", f"{config_dir};config"])
        
        # 收集子模块
        collect_submodules = [
            "uvicorn", "fastapi", "starlette", "pydantic",
            "pynput", "mss", "pyscreeze", "win32com",
            "controllers", "local_engine_core", "api_routes",
        ]
        for mod in collect_submodules:
            cmd.extend(["--collect-submodules", mod])
        
        # 排除不需要的模块
        excludes = ["tkinter", "matplotlib", "numpy", "scipy", "pandas", "IPython", "pytest"]
        for exc in excludes:
            cmd.extend(["--exclude-module", exc])
        
        cmd.append(str(entry_file))
    
    print(f"  Using spec file: {spec_file.exists()}")
    print(f"  Output: {DIST_DIR / 'pyinstaller' / LOCAL_ENGINE_OUTPUT}")
    
    result = subprocess.run(cmd, cwd=BASE_DIR)
    
    if result.returncode == 0:
        exe_path = DIST_DIR / "pyinstaller" / LOCAL_ENGINE_OUTPUT
        
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print(_ok(f"Local Engine built: {exe_path}"))
            print(f"  Size: {size_mb:.1f} MB")
            return True
    
    print(_fail("PyInstaller build failed"))
    return False


def main():
    parser = argparse.ArgumentParser(
        description="UseIt Local Engine Build Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python build_nuitka.py                  # Build with Nuitka (recommended)
  python build_nuitka.py --pyinstaller    # Quick build with PyInstaller (for testing)
  python build_nuitka.py --deploy         # Build and deploy to frontend
  python build_nuitka.py --clean          # Clean build directories
        """
    )
    
    parser.add_argument('--pyinstaller', '-p', action='store_true', 
                        help='Use PyInstaller (faster, for testing) instead of Nuitka')
    parser.add_argument('--onedir', action='store_true', 
                        help='PyInstaller: build as directory instead of single file')
    parser.add_argument('--no-console', action='store_true', 
                        help='PyInstaller: hide console window')
    parser.add_argument('--msvc', type=str, default=None, 
                        help='Nuitka: MSVC toolchain version (e.g. latest)')
    parser.add_argument('--clean', action='store_true', 
                        help='Clean build directories only')
    parser.add_argument('--no-clean', action='store_true', 
                        help='Skip cleaning before build')
    parser.add_argument('--deploy', action='store_true', 
                        help='Deploy to frontend/resources/services/')
    parser.add_argument('--version', action='version', version=f'%(prog)s {VERSION}')
    
    args = parser.parse_args()
    
    print_header(f"UseIt Local Engine Build Script v{VERSION}")
    
    # 只清理
    if args.clean:
        clean_build(DIST_DIR, BUILD_DIR)
        return
    
    # ==================== PyInstaller 快速打包模式 ====================
    if args.pyinstaller:
        print_step("Checking environment...")
        if not check_pyinstaller():
            print("\nInstall PyInstaller: pip install pyinstaller")
            sys.exit(1)
        
        onefile = not args.onedir
        console = not args.no_console
        
        print(f"Mode: PyInstaller ({'onefile' if onefile else 'onedir'}, {'console' if console else 'windowed'})")
        print("Target: Local Engine")
        
        # 清理
        if not args.no_clean:
            clean_build(DIST_DIR, BUILD_DIR)
        
        try:
            if not build_local_engine_pyinstaller(onefile=onefile, console=console):
                sys.exit(1)
            
            # 部署到 Electron 目录
            if args.deploy:
                deploy_to_electron(build_tool="pyinstaller", include_certifi=True, onefile=onefile)
            
            print_header("PyInstaller Build Completed!")
            
            exe_path = DIST_DIR / "pyinstaller" / LOCAL_ENGINE_OUTPUT
            if exe_path.exists():
                print(f"\n  {_ok(f'Output: {exe_path}')}")
                if args.deploy:
                    print(f"\n  {_ok('Deployed to frontend/resources/services/')}")
                else:
                    print(f"\n  {_info('Run with --deploy to copy to frontend/resources/services/')}")
            
        except Exception as e:
            print(f"\n{_fail('Build failed: ' + str(e))}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
        
        return
    
    # ==================== Nuitka 打包模式 ====================
    print_step("Checking environment...")
    
    if not check_nuitka():
        print("\nInstall Nuitka: pip install nuitka")
        sys.exit(1)

    compiler = check_compiler(msvc=args.msvc)
    if not compiler:
        print("\nNuitka requires a C compiler.")
        sys.exit(1)
    
    print("Mode: Nuitka (compiled to native code)")
    print("Target: Local Engine")
    
    # 清理
    if not args.no_clean:
        clean_build(DIST_DIR, BUILD_DIR)
    
    # 构建
    try:
        build_local_engine_nuitka(msvc=args.msvc)
        
        # 创建发布包
        create_release(build_tool="nuitka")
        
        # 部署到 Electron 目录
        if args.deploy:
            deploy_to_electron(build_tool="nuitka", include_certifi=True)
        
        print_header("Nuitka Build Completed Successfully!")
        
        print(f"\n  {_ok('Binaries are compiled to native code')}")
        print(f"\n  Output: {DIST_DIR / 'local_engine' / 'main.dist' / LOCAL_ENGINE_OUTPUT}")
        
        if args.deploy:
            print(f"\n  {_ok('Deployed to frontend/resources/services/')}")
        else:
            print(f"\n  {_info('Run with --deploy to copy to frontend/resources/services/')}")
        
    except Exception as e:
        print(f"\n{_fail('Build failed: ' + str(e))}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
