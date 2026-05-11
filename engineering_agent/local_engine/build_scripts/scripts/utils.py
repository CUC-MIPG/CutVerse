"""
工具函数
"""
import os
import sys
import shutil
import subprocess
from pathlib import Path


def print_header(text: str):
    """打印标题"""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_step(text: str):
    """打印步骤"""
    print(f"\n>>> {text}")


# Windows GBK 控制台兼容的符号
def _ok(msg: str) -> str:
    """成功消息（兼容 GBK）"""
    return f"[OK] {msg}"


def _fail(msg: str) -> str:
    """失败消息（兼容 GBK）"""
    return f"[X] {msg}"


def _warn(msg: str) -> str:
    """警告消息（兼容 GBK）"""
    return f"[!] {msg}"


def _info(msg: str) -> str:
    """信息消息（兼容 GBK）"""
    return f"[i] {msg}"


def module_exists(module_name: str) -> bool:
    """检查模块是否可 import"""
    try:
        import importlib.util
        return importlib.util.find_spec(module_name) is not None
    except Exception:
        return False


def find_openssl_dlls() -> tuple[str | None, str | None]:
    """
    自动查找当前 Python 环境的 OpenSSL DLL 路径。
    返回 (libssl_path, libcrypto_path)，找不到则返回 None。
    """
    search_dirs = []
    python_dir = Path(sys.executable).parent
    
    # 1. 如果是 venv，检查基础环境
    pyvenv_cfg = python_dir.parent / "pyvenv.cfg"
    if pyvenv_cfg.exists():
        try:
            with open(pyvenv_cfg, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.startswith("home"):
                        base_python_dir = Path(line.split("=", 1)[1].strip())
                        search_dirs.append(base_python_dir / "Library" / "bin")
                        search_dirs.append(base_python_dir / "DLLs")
                        search_dirs.append(base_python_dir)
                        print(f"  [i] Detected venv base: {base_python_dir}")
                        break
        except Exception as e:
            print(f"  [!] Failed to read pyvenv.cfg: {e}")
    
    # 2. 当前 Python 目录
    search_dirs.append(python_dir / "Library" / "bin")
    search_dirs.append(python_dir / "DLLs")
    search_dirs.append(python_dir)
    
    # 3. CONDA_PREFIX
    conda_prefix = os.environ.get("CONDA_PREFIX")
    if conda_prefix:
        search_dirs.append(Path(conda_prefix) / "Library" / "bin")
    
    # 4. 系统 PATH
    for p in os.environ.get("PATH", "").split(os.pathsep):
        if p:
            search_dirs.append(Path(p))
    
    libssl_path = None
    libcrypto_path = None
    
    ssl_names = ["libssl-3-x64.dll", "libssl-1_1-x64.dll"]
    crypto_names = ["libcrypto-3-x64.dll", "libcrypto-1_1-x64.dll"]
    
    for d in search_dirs:
        if not d.exists():
            continue
        
        if libssl_path is None:
            for name in ssl_names:
                candidate = d / name
                if candidate.exists():
                    libssl_path = str(candidate)
                    break
        
        if libcrypto_path is None:
            for name in crypto_names:
                candidate = d / name
                if candidate.exists():
                    libcrypto_path = str(candidate)
                    break
        
        if libssl_path and libcrypto_path:
            break
    
    return libssl_path, libcrypto_path


def clean_build(dist_dir: Path, build_dir: Path):
    """
    清理构建目录
    
    Args:
        dist_dir: dist 目录路径
        build_dir: build 目录路径
    """
    print_step("Cleaning build directories...")
    
    def safe_rmtree(path: Path):
        if not path.exists():
            return
        try:
            shutil.rmtree(path)
            print(f"  Removed: {path}")
        except PermissionError as e:
            print(f"  {_warn(f'Cannot remove {path}: {e}')}")
    
    # 清理 dist 和 build 目录
    for d in [build_dir, dist_dir]:
        safe_rmtree(d)
    
    # 清理 Nuitka 缓存
    for pattern in ["*.build", "*.dist", "*.onefile-build"]:
        for cache_dir in Path(".").glob(pattern):
            safe_rmtree(cache_dir)
    
    print(_ok("Clean completed"))
