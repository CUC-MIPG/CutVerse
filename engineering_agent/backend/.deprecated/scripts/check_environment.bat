@echo off
chcp 65001 >nul
echo ====================================
echo Environment Check Tool
echo ====================================
echo.

echo [1/5] Checking Conda installation...
where conda >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Conda not found in PATH
    echo        Please install Anaconda or Miniconda
    echo        Download: https://www.anaconda.com/download
    set CONDA_OK=0
) else (
    echo [OK] Conda is installed
    call conda --version
    set CONDA_OK=1
)
echo.

echo [2/5] Checking Python installation...
where python >nul 2>&1
if errorlevel 1 (
    echo [WARN] Python not found in PATH
    set PYTHON_OK=0
) else (
    echo [OK] Python is installed
    python --version
    set PYTHON_OK=1
)
echo.

echo [3/5] Checking if autocad_env exists...
call conda env list 2>nul | findstr "autocad_env" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Environment 'autocad_env' not found
    echo        Run setup_conda.bat to create it
    set ENV_OK=0
) else (
    echo [OK] Environment 'autocad_env' exists
    set ENV_OK=1
)
echo.

echo [4/5] Checking pip...
if %PYTHON_OK%==1 (
    python -m pip --version >nul 2>&1
    if errorlevel 1 (
        echo [WARN] pip not found
        set PIP_OK=0
    ) else (
        echo [OK] pip is installed
        python -m pip --version
        set PIP_OK=1
    )
) else (
    echo [SKIP] Python not available
    set PIP_OK=0
)
echo.

echo [5/5] Checking pywin32 installation...
if %PYTHON_OK%==1 (
    python -c "import win32com.client" >nul 2>&1
    if errorlevel 1 (
        echo [INFO] pywin32 not installed
        echo        Run: pip install -r requirements.txt
        set PYWIN32_OK=0
    ) else (
        echo [OK] pywin32 is installed
        set PYWIN32_OK=1
    )
) else (
    echo [SKIP] Python not available
    set PYWIN32_OK=0
)
echo.

echo ====================================
echo Summary
echo ====================================
if %CONDA_OK%==1 (
    echo [OK] Conda is ready
) else (
    echo [ACTION REQUIRED] Install Conda
    echo         https://www.anaconda.com/download
)

if %ENV_OK%==1 (
    echo [OK] Environment ready
) else (
    echo [ACTION REQUIRED] Create environment
    echo         Run: setup_conda.bat
)

if %PYWIN32_OK%==1 (
    echo [OK] Dependencies installed
) else (
    echo [ACTION REQUIRED] Install dependencies
    echo         Run: pip install -r requirements.txt
)
echo.

echo ====================================
echo Recommendations
echo ====================================
if %CONDA_OK%==0 (
    echo 1. Install Anaconda or Miniconda
    echo    Anaconda: https://www.anaconda.com/download
    echo    Miniconda: https://docs.conda.io/en/latest/miniconda.html
    echo.
    echo 2. After installation, restart your terminal
    echo.
    echo 3. Run this check again
) else (
    if %ENV_OK%==0 (
        echo - Run: setup_conda.bat
    ) else (
        echo - Everything looks good!
        echo - Run: run_examples.bat to start
    )
)
echo.
pause

