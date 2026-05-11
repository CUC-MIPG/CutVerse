@echo off
:: UseIt Services Status Script

echo ============================================
echo   UseIt Services Status
echo ============================================

echo Checking Local Engine...
tasklist /FI "IMAGENAME eq local_engine.exe" 2>NUL | find /I /N "local_engine.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo   Status: RUNNING
) else (
    echo   Status: STOPPED
)

echo Checking Computer Server...
tasklist /FI "IMAGENAME eq computer_server.exe" 2>NUL | find /I /N "computer_server.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo   Status: RUNNING
) else (
    echo   Status: STOPPED
)

pause
