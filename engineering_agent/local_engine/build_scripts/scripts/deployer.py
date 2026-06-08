"""
部署到 Electron 资源目录
"""
import json
import shutil
import subprocess
import time
from pathlib import Path
from datetime import datetime

from .config import (
    VERSION, DIST_DIR,
    LOCAL_ENGINE_OUTPUT, LOCAL_ENGINE_PORT,
)
from .utils import print_header, print_step, _ok, _warn


def stop_running_services():
    """停止正在运行的服务进程"""
    services = [
        LOCAL_ENGINE_OUTPUT.replace('.exe', ''),
    ]
    
    stopped = []
    for service in services:
        try:
            result = subprocess.run(
                ['taskkill', '/F', '/IM', f'{service}.exe'],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                stopped.append(service)
        except Exception:
            pass
    
    if stopped:
        stopped_str = ", ".join(stopped)
        print(f"  {_ok(f'Stopped services: {stopped_str}')}")
        time.sleep(1)  # 等待进程完全退出
    
    return stopped


def deploy_to_electron(build_tool: str = "nuitka", include_certifi: bool = True, onefile: bool = False):
    """
    复制打包产物到 Electron 资源目录
    
    目录结构：
    frontend/resources/services/
    ├── version.json
    └── local_engine/
        ├── local_engine.exe
        ├── *.dll, *.pyd
        └── certifi/cacert.pem
    
    Args:
        build_tool: 打包工具 ("nuitka" 或 "pyinstaller")
        include_certifi: 是否包含 SSL 证书
        onefile: PyInstaller 是否为单文件模式
    """
    print_header("Deploying to Electron Resources")
    
    # 先停止正在运行的服务
    print_step("Stopping running services...")
    stop_running_services()
    
    # Electron 资源目录
    electron_services_dir = Path(__file__).parent.parent.parent.parent / "frontend" / "resources" / "services"
    
    if not electron_services_dir.exists():
        electron_services_dir.mkdir(parents=True)
        print(f"  Created: {electron_services_dir}")
    
    # 根据打包工具确定输出目录
    if build_tool == "pyinstaller":
        if onefile:
            # PyInstaller 单文件模式
            local_engine_exe = DIST_DIR / "pyinstaller" / LOCAL_ENGINE_OUTPUT
            local_engine_dist = None
        else:
            # PyInstaller 目录模式
            local_engine_dist = DIST_DIR / "local_engine"
            local_engine_exe = None
    else:
        # Nuitka 输出目录
        local_engine_dist = DIST_DIR / "local_engine" / "main.dist"
        local_engine_exe = None
    
    deployed_services = []
    
    # 部署 Local Engine (目录模式)
    if local_engine_dist and local_engine_dist.exists():
        print_step("Deploying Local Engine...")
        target_dir = electron_services_dir / "local_engine"
        
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True)
        
        file_count = 0
        total_size = 0
        for item in local_engine_dist.iterdir():
            dst = target_dir / item.name
            if item.is_dir():
                shutil.copytree(item, dst)
            else:
                shutil.copy2(item, dst)
                total_size += item.stat().st_size
            file_count += 1
        
        print(f"  {_ok(f'Copied {file_count} items ({total_size / 1024 / 1024:.1f} MB)')}")
        deployed_services.append("local_engine")
    
    # 部署 Local Engine (单文件模式)
    elif local_engine_exe and local_engine_exe.exists():
        print_step("Deploying Local Engine (single file)...")
        target_dir = electron_services_dir / "local_engine"
        
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True)
        
        shutil.copy2(local_engine_exe, target_dir / LOCAL_ENGINE_OUTPUT)
        size_mb = local_engine_exe.stat().st_size / 1024 / 1024
        
        print(f"  {_ok(f'Copied {LOCAL_ENGINE_OUTPUT} ({size_mb:.1f} MB)')}")
        deployed_services.append("local_engine")
    
    else:
        dist_path = local_engine_exe or local_engine_dist
        print(f"  {_warn('Local Engine dist not found: ' + str(dist_path))}")
    
    # 复制 certifi/cacert.pem
    if include_certifi and deployed_services:
        print_step("Adding SSL certificates (certifi)...")
        try:
            import certifi
            cacert_src = Path(certifi.where())
            
            for service in deployed_services:
                certifi_dir = electron_services_dir / service / "certifi"
                certifi_dir.mkdir(exist_ok=True)
                shutil.copy2(cacert_src, certifi_dir / "cacert.pem")
                print(f"  {_ok(f'Added certifi/cacert.pem to {service}')}")
        except ImportError:
            print(f"  {_warn('certifi not installed, skipping SSL certificates')}")
        except Exception as e:
            print(f"  {_warn(f'Failed to copy certifi: {e}')}")
    
    # 创建 version.json
    print_step("Creating version.json...")
    version_info = {
        "version": VERSION,
        "build_time": datetime.now().isoformat(),
        "build_tool": build_tool,
        "services": {
            "local_engine": {
                "dir": "local_engine",
                "exe": LOCAL_ENGINE_OUTPUT,
                "port": LOCAL_ENGINE_PORT,
                "description": "Local Engine - Excel, AutoCAD, Desktop Automation (unified service)"
            }
        }
    }
    version_file = electron_services_dir / "version.json"
    version_file.write_text(json.dumps(version_info, indent=2), encoding='utf-8')
    print(f"  {_ok('Created version.json')}")
    
    print(f"\n{_ok('Deployment completed!')}")
    print(f"  Target: {electron_services_dir}")
    print(f"  Services: {', '.join(deployed_services)}")
    
    return deployed_services
