@echo off
title Cloud Backend (Port 8001)
echo ==========================================
echo      Starting Cloud Backend Service
echo ==========================================
echo.
echo This simulates the remote server.
echo Listening on: http://localhost:8001
echo.

cd backend
:: Ensure dependencies are installed (optional check)
:: pip install -r requirements.txt

python -m app.main
pause
