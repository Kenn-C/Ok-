@echo off
REM RetinaFace Installation and Setup Script
REM This script installs RetinaFace properly with all dependencies

setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ==========================================================================
echo           RetinaFace Setup and Installation
echo ==========================================================================
echo.

REM Check if virtual environment exists
if not exist ".venv\Scripts\activate.bat" (
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
)

REM Activate virtual environment
call .venv\Scripts\activate.bat

echo.
echo [Step 1/4] Upgrading pip, setuptools, and wheel...
python -m pip install --upgrade pip setuptools wheel

echo.
echo [Step 2/4] Installing core dependencies...
pip install numpy==1.24.3 opencv-python==4.8.1.78 scikit-image==0.21.0

echo.
echo [Step 3/4] Installing RetinaFace (InsightFace)...
pip install insightface==0.7.3 retina-face==0.0.17

echo.
echo [Step 4/4] Installing other Flask dependencies from requirements.txt...
pip install -r requirements.txt

echo.
echo ==========================================================================
echo           Installation Complete!
echo ==========================================================================
echo.

REM Verify installation
echo Verifying RetinaFace installation...
python -c "from insightface.app import FaceAnalysis; print('[✓] InsightFace RetinaFace available')" 2>nul
if errorlevel 1 (
    python -c "from retinaface.pre_trained_models import get_model; print('[✓] Retina-Face available')" 2>nul
    if errorlevel 1 (
        echo [⚠] Warning: RetinaFace packages not properly installed
        echo Attempting fallback installation...
        pip install --no-cache-dir insightface
    )
)

echo.
echo Verifying Core Dependencies...
python -c "import cv2; import numpy; import tensorflow; print('[✓] Core dependencies verified')" 2>nul
if errorlevel 1 (
    echo [⚠] Warning: Some dependencies may be missing
    echo Please review the error above
)

echo.
echo ==========================================================================
echo           Ready to Run!
echo ==========================================================================
echo.
echo To start the application, run:
echo   run_app_direct.bat
echo.
echo Or run:
echo   python app.py
echo.
pause
