@echo off
echo ==========================================
echo      AutoCAD Agent Packaging Script
echo ==========================================

echo.
echo [1/3] Packaging Local Engine (Python)...
cd local_engine
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
pyinstaller --noconsole --onefile --name autocad_engine main.py
if %errorlevel% neq 0 (
    echo Failed to package Local Engine!
    exit /b %errorlevel%
)
cd ..
echo Local Engine packaged successfully.

echo.
echo [2/3] Preparing Electron Resources...
if not exist frontend\resources\bin mkdir frontend\resources\bin
copy local_engine\dist\autocad_engine.exe frontend\resources\bin\
if %errorlevel% neq 0 (
    echo Failed to copy autocad_engine.exe!
    exit /b %errorlevel%
)
echo Engine copied to frontend resources.

echo.
echo [3/3] Packaging Frontend (Electron)...
cd frontend
call npm install
call npm run pack
if %errorlevel% neq 0 (
    echo Failed to build frontend!
    cd ..
    exit /b %errorlevel%
)
echo Frontend built successfully.

echo.
echo ==========================================
echo      Packaging Completed!
echo      Installer is in: frontend/dist/
echo ==========================================
pause
