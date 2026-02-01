@echo off
REM System Diagnostic Script for Facial Recognition Application

setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ===========================================================
echo   SYSTEM DIAGNOSTICS - Facial Recognition Application
echo ===========================================================
echo.

REM Check Python installation
echo [1] Checking Python installation...
python --version > nul 2>&1
if errorlevel 1 (
    echo [✗] Python not found in PATH!
    echo Please install Python 3.9+ from https://www.python.org
    goto :error
)
for /f "tokens=*" %%i in ('python --version') do set PYTHON_VER=%%i
echo [✓] %PYTHON_VER%

REM Check virtual environment
echo.
echo [2] Checking virtual environment...
if exist ".venv\Scripts\python.exe" (
    echo [✓] Virtual environment exists
) else (
    echo [⚠] Virtual environment does not exist
    echo    Creating now...
    python -m venv .venv
)

REM Activate and check packages
echo.
echo [3] Activating virtual environment and checking packages...
call .venv\Scripts\activate.bat

echo.
echo [4] Checking core dependencies...
python -c "import cv2; print(f'  OpenCV: {cv2.__version__}')" 2>nul || echo [✗] OpenCV not installed
python -c "import numpy; print(f'  NumPy: {numpy.__version__}')" 2>nul || echo [✗] NumPy not installed
python -c "import flask; print(f'  Flask: {flask.__version__}')" 2>nul || echo [✗] Flask not installed
python -c "import PIL; print(f'  Pillow: {PIL.__version__}')" 2>nul || echo [✗] Pillow not installed

echo.
echo [5] Checking RetinaFace packages...
python -c "from insightface.app import FaceAnalysis; print('  [✓] InsightFace RetinaFace')" 2>nul || (
    echo   [✗] InsightFace not installed
)
python -c "from retinaface.pre_trained_models import get_model; print('  [✓] Retina-Face')" 2>nul || (
    echo   [✗] Retina-Face not installed
)

echo.
echo [6] Checking application files...
if exist "app.py" (echo   [✓] app.py) else (echo   [✗] app.py missing)
if exist "facial_detection.py" (echo   [✓] facial_detection.py) else (echo   [✗] facial_detection.py missing)
if exist "requirements.txt" (echo   [✓] requirements.txt) else (echo   [✗] requirements.txt missing)

echo.
echo ===========================================================
echo   DIAGNOSTICS COMPLETE
echo ===========================================================
echo.
echo To fix issues, run:
echo   1. setup_retinaface.bat  - Install RetinaFace packages
echo   2. run_app.bat           - Start the application
echo.
pause
exit /b 0

:error
echo.
echo ===========================================================
echo   DIAGNOSTIC FAILED
echo ===========================================================
pause
exit /b 1
