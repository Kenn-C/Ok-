@echo off
REM Direct Flask App Runner - No PowerShell Required
REM This script activates the virtual environment and runs the Flask app directly

setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ==========================================================================
echo         Flask Application - Direct Launcher (No PowerShell)
echo ==========================================================================
echo.

REM Check if virtual environment exists
if not exist ".venv\Scripts\activate.bat" (
    echo ERROR: Virtual environment not found at .venv\Scripts\activate.bat
    echo Please run: python -m venv .venv
    echo Then: .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM Activate virtual environment
echo [1/3] Activating Virtual Environment...
call .venv\Scripts\activate.bat

if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)

echo [✓] Virtual Environment Activated!
echo.

REM Verify Python is accessible
echo [2/3] Verifying Python Installation...
python --version
if errorlevel 1 (
    echo ERROR: Python not accessible
    pause
    exit /b 1
)

echo [✓] Python is accessible!
echo.

REM Check for required packages
echo [3/3] Checking RetinaFace Installation...
python -c "import sys; sys.path.insert(0, '.'); from facial_detection import RETINAFACE_AVAILABLE; print('[✓] RetinaFace Available!' if RETINAFACE_AVAILABLE else '[⚠] RetinaFace Not Available - using Haar Cascades')" 2>nul || (
    echo [⚠] Warning: Could not verify RetinaFace - will attempt detection
)

echo.
echo ==========================================================================
echo         Starting Flask Application
echo ==========================================================================
echo.
echo Application URL: http://localhost:5000
echo Admin Panel:     http://localhost:5000/admin-login
echo Dashboard:       http://localhost:5000/dashboard
echo Mobile App:      http://localhost:5000/mobile-app
echo.
echo Press Ctrl+C to stop the server
echo.

REM Run the Flask app
python app.py

if errorlevel 1 (
    echo.
    echo ERROR: Flask app exited with error code %errorlevel%
    pause
    exit /b 1
)

pause
