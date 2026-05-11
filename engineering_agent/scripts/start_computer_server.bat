@echo off
title Computer Server (Port 8080)
echo ==========================================
echo     Starting Computer Server (CUA)
echo ==========================================
echo.
echo This service provides screen control capabilities.
echo Listening on: http://127.0.0.1:8080
echo.
echo Note: This is required for Computer Use features.
echo       Make sure 'cua-computer' package is installed.
echo.

python -m computer_server --port 8080

pause



