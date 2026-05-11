"""
环境检查函数
"""
import sys
import subprocess
import os

from .utils import _ok, _fail, _warn


def check_nuitka() -> bool:
    """检查 Nuitka 是否安装"""
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'nuitka', '--version'],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            version = result.stdout.strip().split('\n')[0]
            print(_ok(f"Nuitka: {version}"))
            return True
    except Exception:
        pass
    
    print(_fail("Nuitka not found"))
    print("  Install with: pip install nuitka")
    return False


def check_pyinstaller() -> bool:
    """检查 PyInstaller 是否安装"""
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'PyInstaller', '--version'],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print(_ok(f"PyInstaller: {result.stdout.strip()}"))
            return True
    except Exception:
        pass
    
    print(_fail("PyInstaller not found"))
    print("  Install with: pip install pyinstaller")
    return False


def check_compiler(msvc: str | None = None) -> str | None:
    """
    检查 C 编译器 (Nuitka 需要)
    """
    msvc_flag = msvc or os.environ.get("NUITKA_MSVC") or "latest"
    
    # 1) 让 Nuitka 自己探测 MSVC
    try:
        result = subprocess.run(
            [sys.executable, "-m", "nuitka", f"--msvc={msvc_flag}", "--version"],
            capture_output=True,
            text=True,
        )
        out = (result.stdout or "") + "\n" + (result.stderr or "")
        if result.returncode == 0 and ("Version C compiler:" in out or "cl.exe" in out):
            compiler_line = ""
            for line in out.splitlines():
                if "Version C compiler:" in line:
                    compiler_line = line.strip()
                    break
            if compiler_line:
                print(_ok(f"MSVC compiler found via Nuitka ({msvc_flag})"))
                print(f"  {compiler_line}")
            else:
                print(_ok(f"MSVC compiler found via Nuitka ({msvc_flag})"))
            return "msvc"
    except Exception:
        pass

    # 2) 尝试 where.exe cl.exe
    try:
        result = subprocess.run(
            ["where.exe", "cl.exe"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout.strip():
            print(_ok("MSVC compiler found (cl.exe in PATH)"))
            return "msvc"
    except Exception:
        pass

    # 3) 检查 MinGW
    try:
        result = subprocess.run(
            ["gcc", "--version"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            print(_ok("GCC/MinGW compiler found"))
            return "mingw"
    except FileNotFoundError:
        pass

    print(_warn("No C compiler found (required for Nuitka)"))
    print("  Option 1: Install Visual Studio Build Tools")
    print("  Option 2: Install MinGW64")
    return None

