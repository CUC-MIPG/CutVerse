@echo off
setlocal
title osworld-bench-win launcher + local engine deploy

echo ==========================================
echo   osworld-bench-win  one-shot launcher
echo ==========================================
echo.
echo 1. Build and deploy Local Engine to frontend/resources/services
echo 2. Start the host-side agent FastAPI + Electron frontend
echo.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "REPO_ROOT=%%~fI"
set "UV_CACHE_DIR=%REPO_ROOT%\.uv-cache"

if not exist "%UV_CACHE_DIR%" (
  mkdir "%UV_CACHE_DIR%" >nul 2>&1
)

where uv >nul 2>&1
if errorlevel 1 (
  echo [ERROR] uv not found in PATH.
  pause
  exit /b 1
)

echo [STEP] Building and deploying Local Engine...
uv run python "%REPO_ROOT%\engineering_agent\local_engine\build_scripts\build_nuitka.py" --pyinstaller --deploy
if errorlevel 1 (
  echo [ERROR] Local Engine build/deploy failed.
  echo [INFO] UV_CACHE_DIR=%UV_CACHE_DIR%
  pause
  exit /b 1
)

echo.
echo [STEP] Starting host launcher...
set "AGENT_PORT=18326"
set "VITE_AGENT_URL=http://127.0.0.1:18326"
call "%SCRIPT_DIR%start_all.bat"
