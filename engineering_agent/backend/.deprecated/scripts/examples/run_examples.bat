@echo off
chcp 65001 >nul
echo ====================================
echo AutoCAD Automation - Examples
echo ====================================
echo.
echo Make sure AutoCAD is already open!
echo.

REM Try to activate conda environment
where conda >nul 2>&1
if not errorlevel 1 (
    call conda activate autocad_env 2>nul
    if not errorlevel 1 (
        echo [OK] Using Conda environment: autocad_env
    ) else (
        echo [INFO] Using system Python
    )
) else (
    echo [INFO] Using system Python (Conda not found)
)

echo.
pause
python examples.py
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to run examples!
    echo.
    echo Please check:
    echo 1. Python is installed
    echo 2. Dependencies are installed: pip install -r requirements.txt
    echo 3. AutoCAD is open
    echo.
    pause
)
pause

