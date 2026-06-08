@echo off
setlocal
title Local Engine (Port 8324)
echo ==========================================
echo      Starting Local Engine
echo ==========================================
echo.
echo OSWorld-Win benchmark build:
echo - Runs the Computer Use controller (mouse / keyboard / screen).
echo - Other controllers (Excel / Word / PPT / AutoCAD / Browser) were
echo   removed in P1 -- this server now only exposes /api/v1/computer/*.
echo.
echo Listening on: http://localhost:8324
echo.

echo Stopping any process running on port 8324...
for /f "tokens=5" %%a in ('netstat -aon ^| find ":8324" ^| find "LISTENING"') do taskkill /f /pid %%a >nul 2>&1
echo.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "REPO_ROOT=%%~fI"
set "LOCAL_ENGINE_DIR=%REPO_ROOT%\engineering_agent\local_engine"
set "UV_CACHE_DIR=%REPO_ROOT%\.uv-cache"

if not exist "%LOCAL_ENGINE_DIR%\main.py" (
  echo [ERROR] Local Engine main.py not found:
  echo         "%LOCAL_ENGINE_DIR%\main.py"
  exit /b 1
)

cd /d "%LOCAL_ENGINE_DIR%"
uv run python main.py
pause
