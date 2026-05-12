@echo off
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

:: --- Agent FastAPI (host) ---
:: Listens on http://127.0.0.1:8326 by default.
:: `uv run` picks up .env via python-dotenv (loaded by `agent/__init__.py`).
start "agent FastAPI" cmd /k "cd .. && uv run uvicorn agent.api:app --host %%AGENT_HOST:127.0.0.1%% --port %%AGENT_PORT:8326%%"

:: --- Frontend (host, Electron) ---
cd ..\frontend
pnpm dev
