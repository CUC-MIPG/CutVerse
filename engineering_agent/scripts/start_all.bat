@echo off
title osworld-bench-win launcher
echo ==========================================
echo   osworld-bench-win — dev launcher
echo ==========================================
echo.
echo Starts the host-side agent FastAPI + the Electron frontend.
echo The Local Engine is expected to be running INSIDE the target
echo Windows VM at http://^<vm-ip^>:8324; start it via the VM
echo (`start_local_engine.bat` deployed by serviceDeployer.ts).
echo.

:: --- Agent FastAPI (host) ---
:: Listens on http://127.0.0.1:8326 by default.
start "agent FastAPI" cmd /k "cd .. && uv run uvicorn agent.api:app --host 127.0.0.1 --port 8326"

:: --- Frontend (host, Electron) ---
cd ..\frontend
pnpm dev
