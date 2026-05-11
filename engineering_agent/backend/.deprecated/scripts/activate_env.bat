@echo off
chcp 65001 >nul
echo ====================================
echo Activating Conda Environment
echo ====================================
echo.

where conda >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Conda not found!
    echo.
    echo Please install Anaconda or Miniconda:
    echo - Anaconda: https://www.anaconda.com/download
    echo - Miniconda: https://docs.conda.io/en/latest/miniconda.html
    echo.
    echo Or use system Python:
    echo   pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

call conda activate autocad_env

if errorlevel 1 (
    echo [ERROR] Failed to activate environment!
    echo.
    echo Possible reasons:
    echo 1. Environment not created yet - Run: setup_conda.bat
    echo 2. Conda not configured properly
    echo.
    pause
    exit /b 1
)

echo [SUCCESS] Environment activated!
echo.
echo Current Python version:
python --version
echo.
echo Installed packages:
pip list | findstr pywin32
echo.
echo ====================================
echo You can now:
echo ====================================
echo 1. Run examples: python examples.py
echo 2. Use controller: python autocad_controller.py
echo 3. Or run: run_examples.bat
echo.

cmd /k

