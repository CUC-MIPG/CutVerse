@echo off
setlocal
title osworld-bench-win launcher
echo ==========================================
echo   osworld-bench-win  dev launcher
echo ==========================================
echo.
echo Starts the host-side agent FastAPI + the Electron frontend.
echo The Local Engine is expected to be running INSIDE the target
echo Windows VM at http://^<vm-ip^>:8324 (Scheduled Task
echo `UseItLocalEngine`, deployed by serviceDeployer.ts).
echo.
echo Reads .env at the repo root for ports / model defaults; see
echo .env.example. Override AGENT_HOST / AGENT_PORT to relocate.
echo.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "REPO_ROOT=%%~fI"
set "FRONTEND_DIR=%REPO_ROOT%\engineering_agent\frontend"

if not defined AGENT_HOST set "AGENT_HOST=127.0.0.1"
if not defined AGENT_PORT set "AGENT_PORT=8326"
if not defined VITE_AGENT_URL set "VITE_AGENT_URL=http://%AGENT_HOST%:%AGENT_PORT%"

set "AGENT_PORT_IN_USE=0"
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%AGENT_PORT% .*LISTENING"') do (
  set "AGENT_PORT_IN_USE=1"
  set "AGENT_PORT_PID=%%P"
)
if "%AGENT_PORT_IN_USE%"=="1" (
  echo [ERROR] AGENT_PORT %AGENT_PORT% is already in use by PID %AGENT_PORT_PID%.
  echo        This can route UI traffic to a stale backend process.
  echo        Choose another port, e.g.:
  echo          set AGENT_PORT=18326
  echo          engineering_agent\scripts\start_all_with_local_engine.bat
  exit /b 1
)

:: --- Agent FastAPI (host) ---
:: Listens on http://127.0.0.1:8326 by default.
:: `uv run` picks up .env via python-dotenv (loaded by `agent/__init__.py`).
start "agent FastAPI" cmd /k "cd /d ""%REPO_ROOT%"" && uv run uvicorn agent.api:app --host %AGENT_HOST% --port %AGENT_PORT%"

:: --- Frontend (host, Electron) ---
if not exist "%FRONTEND_DIR%\package.json" (
  echo [ERROR] Frontend package.json not found:
  echo         "%FRONTEND_DIR%\package.json"
  echo Check repository integrity or FRONTEND_DIR resolution.
  exit /b 1
)

where pnpm >nul 2>&1
if errorlevel 1 (
  echo [ERROR] pnpm not found in PATH.
  echo Install pnpm first, then run:
  echo   pnpm -C "%FRONTEND_DIR%" install
  echo   pnpm -C "%FRONTEND_DIR%" dev
  exit /b 1
)

if not defined ELECTRON_MIRROR set "ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/"

if not exist "%FRONTEND_DIR%\node_modules\electron" (
  echo [INFO] Installing frontend dependencies...
  pnpm.cmd -C "%FRONTEND_DIR%" install
  if errorlevel 1 (
    echo [ERROR] pnpm install failed.
    echo Hint: try again with a stable network or set ELECTRON_MIRROR manually.
    exit /b 1
  )
)

pnpm.cmd -C "%FRONTEND_DIR%" dev
