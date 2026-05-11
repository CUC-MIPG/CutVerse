"""
发布包创建
"""
import json
import shutil
from pathlib import Path
from datetime import datetime

from .config import (
    VERSION, DIST_DIR, OUTPUT_DIR,
    LOCAL_ENGINE_OUTPUT, LOCAL_ENGINE_PORT,
)
from .utils import print_header, print_step, _ok, _warn


def create_release(build_tool: str = "nuitka") -> Path:
    """创建发布包"""
    print_header("Creating Release Package")
    
    OUTPUT_DIR.mkdir(exist_ok=True)
    release_name = f"useit_local_engine_v{VERSION}_{build_tool}"
    release_dir = OUTPUT_DIR / release_name
    
    if release_dir.exists():
        shutil.rmtree(release_dir)
    release_dir.mkdir(parents=True)
    
    print_step("Copying executables...")
    
    # 复制 EXE 文件
    # Nuitka standalone 模式下，exe 在 main.dist 子目录
    if build_tool == "nuitka":
        local_engine_exe = DIST_DIR / "local_engine" / "main.dist" / LOCAL_ENGINE_OUTPUT
    else:
        local_engine_exe = DIST_DIR / LOCAL_ENGINE_OUTPUT.replace('.exe', '') / LOCAL_ENGINE_OUTPUT
    
    if local_engine_exe.exists():
        shutil.copy(local_engine_exe, release_dir / LOCAL_ENGINE_OUTPUT)
        size_mb = local_engine_exe.stat().st_size / 1024 / 1024
        print(f"  {_ok(LOCAL_ENGINE_OUTPUT)} ({size_mb:.1f} MB)")
    else:
        print(f"  {_warn(LOCAL_ENGINE_OUTPUT + ' not found')}")
    
    print_step("Creating directories and config files...")
    
    (release_dir / "logs").mkdir()
    (release_dir / "config").mkdir()
    
    # 复制配置文件
    config_dir = Path("config")
    if config_dir.exists():
        for f in config_dir.glob("*"):
            if f.is_file() and not f.name.endswith('.example.json'):
                shutil.copy(f, release_dir / "config" / f.name)
                print(f"  {_ok('config/' + f.name)}")
    
    # 创建示例配置
    example_config = {
        "openai_api_key": "sk-your-api-key-here",
        "anthropic_api_key": ""
    }
    (release_dir / "config" / "api_keys.example.json").write_text(
        json.dumps(example_config, indent=2), encoding='utf-8'
    )
    
    print_step("Creating version.json...")
    
    version_info = {
        "version": VERSION,
        "build_time": datetime.now().isoformat(),
        "build_tool": build_tool,
        "services": {
            "local_engine": {
                "exe": LOCAL_ENGINE_OUTPUT,
                "port": LOCAL_ENGINE_PORT,
                "description": "Local Engine - Excel, AutoCAD, Desktop Automation (unified service)"
            }
        }
    }
    (release_dir / "version.json").write_text(
        json.dumps(version_info, indent=2), encoding='utf-8'
    )
    
    print_step("Creating startup scripts...")
    _create_scripts(release_dir)
    
    print_step("Creating ZIP archive...")
    
    zip_path = OUTPUT_DIR / f"{release_name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    
    shutil.make_archive(
        str(OUTPUT_DIR / release_name),
        'zip',
        OUTPUT_DIR,
        release_name
    )
    
    zip_size = zip_path.stat().st_size / 1024 / 1024
    
    print(f"\n{_ok('Release package created:')}")
    print(f"  Path: {zip_path}")
    print(f"  Size: {zip_size:.1f} MB")
    
    return zip_path


def _create_scripts(release_dir: Path):
    """创建启动/停止脚本"""
    
    # 启动脚本
    start_bat = f'''@echo off
:: UseIt Local Engine Startup Script
:: Version: {VERSION}

echo ============================================
echo   UseIt Local Engine Launcher
echo ============================================
echo.

tasklist /FI "IMAGENAME eq {LOCAL_ENGINE_OUTPUT}" 2>NUL | find /I /N "{LOCAL_ENGINE_OUTPUT}">NUL
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Local Engine is already running
) else (
    echo Starting Local Engine...
    start "" /B "%~dp0{LOCAL_ENGINE_OUTPUT}"
)

echo.
echo ============================================
echo   Local Engine Started Successfully
echo ============================================
echo   - API: http://127.0.0.1:{LOCAL_ENGINE_PORT}
echo   - Docs: http://127.0.0.1:{LOCAL_ENGINE_PORT}/docs
echo ============================================
pause > nul
'''
    (release_dir / "start_service.bat").write_text(start_bat, encoding='utf-8')
    
    # 停止脚本
    stop_bat = f'''@echo off
:: UseIt Local Engine Stop Script

echo Stopping Local Engine...

taskkill /F /IM {LOCAL_ENGINE_OUTPUT} 2>nul

echo Local Engine stopped.
pause
'''
    (release_dir / "stop_service.bat").write_text(stop_bat, encoding='utf-8')
    
    # 状态检查脚本
    status_bat = f'''@echo off
:: UseIt Local Engine Status Script

echo ============================================
echo   UseIt Local Engine Status
echo ============================================

echo Checking Local Engine...
tasklist /FI "IMAGENAME eq {LOCAL_ENGINE_OUTPUT}" 2>NUL | find /I /N "{LOCAL_ENGINE_OUTPUT}">NUL
if "%ERRORLEVEL%"=="0" (
    echo   Status: RUNNING
    echo   API: http://127.0.0.1:{LOCAL_ENGINE_PORT}
) else (
    echo   Status: STOPPED
)

pause
'''
    (release_dir / "check_status.bat").write_text(status_bat, encoding='utf-8')
