@echo off
echo ==========================================
echo      Stopping Demo Parser Services
echo ==========================================
echo.

echo Stopping services on demo parser ports (18001-18009)...

for %%p in (18002 18005 18007 18008 18009) do (
    echo Checking port %%p...
    for /f "tokens=5" %%a in ('netstat -aon ^| find ":%%p" ^| find "LISTENING"') do (
        echo   Killing process %%a on port %%p
        taskkill /f /pid %%a >nul 2>&1
    )
)

echo.
echo All Demo Parser services stopped.
pause
