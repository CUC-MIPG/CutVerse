@echo off
:: UseIt Local Engine Stop Script

echo Stopping Local Engine...

taskkill /F /IM local_engine.exe 2>nul

echo Local Engine stopped.
pause
