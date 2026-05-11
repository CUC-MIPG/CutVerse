@echo off
chcp 65001 >nul
echo ====================================
echo Quick Installation (System Python)
echo ====================================
echo.

echo [1/3] Checking Python...
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo.
    echo Please install Python first:
    echo https://www.python.org/downloads/
    echo.
    echo Make sure to check "Add Python to PATH" during installation!
    echo.
    pause
    exit /b 1
)

echo [OK] Python found:
python --version
echo.

echo [2/3] Installing dependencies...
pip install pywin32

if errorlevel 1 (
    echo [ERROR] Installation failed!
    pause
    exit /b 1
)

echo.
echo [3/3] Verifying installation...
python -c "import win32com.client; print('[OK] pywin32 installed successfully!')"

if errorlevel 1 (
    echo [ERROR] Verification failed!
    pause
    exit /b 1
)

echo.
echo ====================================
echo [SUCCESS] Installation Complete!
echo ====================================
echo.
echo You can now:
echo 1. Open AutoCAD
echo 2. Run: run_examples.bat
echo.
echo Or test directly: python examples.py
echo.
pause

