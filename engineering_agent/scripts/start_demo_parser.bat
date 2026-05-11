@echo off
chcp 65001 >nul
title Demo Parser Services
echo ==========================================
echo      Starting Demo Parser Services
echo ==========================================
echo.
echo This starts all Demo Parser microservices.
echo Main entry point: http://localhost:18008 (Orchestrator)
echo.

:: Clear all proxy settings to avoid connection issues
:: Windows usually has direct internet access, no proxy needed
:: If you need proxy for Google API, set it in .env file as OPENAI_PROXY
set HTTP_PROXY=
set HTTPS_PROXY=
set http_proxy=
set https_proxy=
set NO_PROXY=
set no_proxy=
echo Proxy settings cleared (direct connection)

:: Navigate to demo_parser directory
cd /d "%~dp0..\demo_parser"

echo.
echo Starting services with uvicorn...
echo.
echo Service Ports:
echo   - UI Element Service:        http://localhost:18002
echo   - Trace Service:             http://localhost:18005
echo   - Action Caption Service:    http://localhost:18007
echo   - Orchestrator Service:      http://localhost:18008 (Main)
echo   - Trace Hierarchy Service:   http://localhost:18009
echo.

:: Kill any existing processes on these ports
echo Stopping any existing services on demo parser ports...
for %%p in (18002 18005 18007 18008 18009) do (
    for /f "tokens=5" %%a in ('netstat -aon ^| find ":%%p" ^| find "LISTENING"') do (
        taskkill /f /pid %%a >nul 2>&1
    )
)
echo.

:: Create logs directory
if not exist "demo_parser_services\logs" mkdir "demo_parser_services\logs"

:: Start services in separate windows
echo Starting UI Element Service (18002)...
start "ui_element_service" cmd /c "cd demo_parser_services && python -m uvicorn services.ui_element_service.app:app --host 0.0.0.0 --port 18002"

echo Starting Trace Service (18005)...
start "trace_service" cmd /c "cd demo_parser_services && python -m uvicorn services.trace_service.app:app --host 0.0.0.0 --port 18005"

echo Starting Action Caption Service (18007)...
start "action_caption_service" cmd /c "cd demo_parser_services && python -m uvicorn services.action_caption_service.app:app --host 0.0.0.0 --port 18007"

echo Starting Orchestrator Service (18008)...
start "orchestrator_service" cmd /c "cd demo_parser_services && python -m uvicorn services.orchestrator_service.app:app --host 0.0.0.0 --port 18008"

echo Starting Trace Hierarchy Service (18009)...
start "trace_hierarchy_service" cmd /c "cd demo_parser_services && python -m uvicorn services.trace_hierarchy_service.app:app --host 0.0.0.0 --port 18009"

echo.
echo ==========================================
echo All services are starting in separate windows.
echo.
echo Wait a few seconds for services to initialize...
timeout /t 5 /nobreak >nul

echo.
echo Checking service health...
echo.

:: Check health endpoints
curl -s http://localhost:18008/health >nul 2>&1 && (
    echo   [OK] Orchestrator Service (18008) is responding
) || (
    echo   [..] Orchestrator Service (18008) still starting...
)

curl -s http://localhost:18009/health >nul 2>&1 && (
    echo   [OK] Trace Hierarchy Service (18009) is responding
) || (
    echo   [..] Trace Hierarchy Service (18009) still starting...
)

echo.
echo ==========================================
echo Demo Parser Services Started!
echo.
echo Test the orchestrator:
echo   curl http://localhost:18008/health
echo.
echo To stop all services, close the service windows or run:
echo   scripts\stop_demo_parser.bat
echo ==========================================
pause
