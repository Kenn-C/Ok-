@echo off
REM Facial Recognition Application Launcher
REM This batch script starts the Flask app with proper environment setup

setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ===========================================================
echo  Facial Recognition Visitor Detection System
echo ===========================================================
echo.

REM Create virtual environment if it doesn't exist
if not exist ".venv" (
    echo [1/4] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo.
        echo ERROR: Failed to create virtual environment
        echo Make sure Python 3.9+ is installed and in PATH
        echo.
        pause
        exit /b 1
    )
    echo [✓] Virtual environment created
)

REM Activate virtual environment
echo [2/4] Activating virtual environment...
call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo.
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)
echo [✓] Virtual environment activated

REM Install/upgrade dependencies
echo [3/4] Installing dependencies...
pip install --upgrade pip setuptools wheel > nul 2>&1
pip install -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo WARNING: Some packages may not have installed correctly
    echo Please check requirements.txt for issues
    echo.
)
echo [✓] Dependencies installed

REM Check RetinaFace availability
echo [4/4] Verifying RetinaFace installation...
python -c "from insightface.app import FaceAnalysis; print('[✓] InsightFace RetinaFace available')" 2>nul
if errorlevel 1 (
    python -c "from retinaface.pre_trained_models import get_model; print('[✓] Retina-Face available')" 2>nul
    if errorlevel 1 (
        echo.
        echo [⚠] WARNING: RetinaFace not properly installed!
        echo The application will fall back to OpenCV Haar Cascades
        echo For better detection, install RetinaFace:
        echo.
        echo   pip install insightface retina-face
        echo.
    )
)

REM Start the Flask application
echo.
echo ===========================================================
echo Starting application...
echo ===========================================================
echo.
python app.py

REM If app crashes, show the error
if errorlevel 1 (
    echo.
    echo ===========================================================
    echo Application encountered an error!
    echo ===========================================================
    echo.
    pause
)
