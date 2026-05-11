@echo off
:: UseIt Services Stop Script

echo Stopping UseIt Services...

taskkill /F /IM local_engine.exe 2>nul
taskkill /F /IM computer_server.exe 2>nul

echo All services stopped.
pause
