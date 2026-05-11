@echo off
:: UseIt Local Engine Status Script

echo ============================================
echo   UseIt Local Engine Status
echo ============================================

echo Checking Local Engine...
tasklist /FI "IMAGENAME eq local_engine.exe" 2>NUL | find /I /N "local_engine.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo   Status: RUNNING
    echo   API: http://127.0.0.1:8324
) else (
    echo   Status: STOPPED
)

pause
