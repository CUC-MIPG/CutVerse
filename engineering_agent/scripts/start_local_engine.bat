@echo off
title Local Engine (Port 8000)
echo ==========================================
echo      Starting Local Engine
echo ==========================================
echo.
echo This simulates the local client background process.
echo Listening on: http://localhost:8324
echo.

echo Stopping any process running on port 8324...
for /f "tokens=5" %%a in ('netstat -aon ^| find ":8324" ^| find "LISTENING"') do taskkill /f /pid %%a >nul 2>&1
echo.

cd local_engine
:: Ensure dependencies are installed (optional check)
:: pip install -r requirements.txt

python main.py
pause

