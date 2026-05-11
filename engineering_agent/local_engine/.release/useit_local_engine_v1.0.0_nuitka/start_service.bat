@echo off
:: UseIt Local Engine Startup Script
:: Version: 1.0.0

echo ============================================
echo   UseIt Local Engine Launcher
echo ============================================
echo.

tasklist /FI "IMAGENAME eq local_engine.exe" 2>NUL | find /I /N "local_engine.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Local Engine is already running
) else (
    echo Starting Local Engine...
    start "" /B "%~dp0local_engine.exe"
)

echo.
echo ============================================
echo   Local Engine Started Successfully
echo ============================================
echo   - API: http://127.0.0.1:8324
echo   - Docs: http://127.0.0.1:8324/docs
echo ============================================
pause > nul
