@echo off
:: UseIt Services Startup Script
:: Version: 1.0.0

echo ============================================
echo   UseIt Services Launcher
echo ============================================
echo.

tasklist /FI "IMAGENAME eq computer_server.exe" 2>NUL | find /I /N "computer_server.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Computer Server is already running
) else (
    echo Starting Computer Server...
    start "" /B "%~dp0computer_server.exe"
)

timeout /t 2 /nobreak > nul

tasklist /FI "IMAGENAME eq local_engine.exe" 2>NUL | find /I /N "local_engine.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [WARNING] Local Engine is already running
) else (
    echo Starting Local Engine...
    start "" /B "%~dp0local_engine.exe"
)

echo.
echo ============================================
echo   Services Started Successfully
echo ============================================
echo   - Local Engine:    http://127.0.0.1:8324
echo   - Computer Server: http://127.0.0.1:8080
echo ============================================
pause > nul
