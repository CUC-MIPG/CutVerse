@echo off
chcp 65001 >nul
echo ====================================
echo AutoCAD Automation - Installation
echo ====================================
echo.
echo Choose installation method:
echo.
echo 1. Use Conda environment (Recommended)
echo 2. Use system Python
echo 3. Check environment status
echo 4. Exit
echo.
set /p choice="Enter option (1-4): "

if "%choice%"=="1" (
    echo.
    echo Installing with Conda environment...
    call setup_conda.bat
    goto end
)

if "%choice%"=="2" (
    echo.
    echo Installing with system Python...
    echo Installing dependencies...
    pip install -r requirements.txt
    
    if errorlevel 1 (
        echo.
        echo [ERROR] Installation failed!
        pause
        exit /b 1
    )
    
    echo.
    echo ====================================
    echo [SUCCESS] Installation complete!
    echo ====================================
    echo.
    echo Usage:
    echo 1. Open AutoCAD
    echo 2. Run: python examples.py
    echo.
    goto end
)

if "%choice%"=="3" (
    echo.
    call check_environment.bat
    goto end
)

if "%choice%"=="4" (
    exit /b 0
)

echo Invalid option!
pause
exit /b 1

:end
pause

