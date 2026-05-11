@echo off
echo Starting AutoCAD Agent System...

:: Start Backend
start "Backend Server" cmd /k "cd backend && python server.py"

:: Start Frontend
cd frontend
pnpm dev

