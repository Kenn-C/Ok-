@echo off
REM Test Script for RetinaFace Integration
REM This script verifies that RetinaFace is properly integrated and working

setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ===========================================================
echo  RetinaFace Integration Verification
echo ===========================================================
echo.

REM Activate virtual environment
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
) else (
    echo ERROR: Virtual environment not found
    echo Please run: setup_retinaface.bat
    pause
    exit /b 1
)

echo.
echo [TEST 1] Python Import Check
echo ==============================
python -c "import cv2; import numpy; import flask; print('[✓] Core packages OK')" 2>nul || (
    echo [✗] Core packages missing
    echo Fix: pip install -r requirements.txt
)

echo.
echo [TEST 2] RetinaFace Package Check
echo ==================================
python -c "from insightface.app import FaceAnalysis; print('[✓] InsightFace available')" 2>nul
if errorlevel 1 (
    python -c "from retinaface.pre_trained_models import get_model; print('[✓] Retina-Face available')" 2>nul
    if errorlevel 1 (
        echo [✗] RetinaFace not installed
        echo Fix: pip install insightface retina-face
    )
)

echo.
echo [TEST 3] Model Loading Check
echo =============================
python -c "^
import sys;^
sys.path.insert(0, '.^');^
from facial_detection import get_retinaface_model, RETINAFACE_TYPE;^
print(f'[✓] RetinaFace type: {RETINAFACE_TYPE}');^
model = get_retinaface_model();^
if model is not None:^
    print('[✓] Model loaded successfully')^
else:^
    print('[✗] Model failed to load')^
" 2>nul || (
    echo [✗] Model loading failed
)

echo.
echo [TEST 4] Face Detection Test
echo =============================
python -c "^
import sys;^
import numpy as np;^
sys.path.insert(0, '.^');^
from facial_detection import FacialPreprocessor;^
print('[*] Creating test image...');^
test_img = np.ones((480, 640, 3), dtype=np.uint8) * 100;^
preprocessor = FacialPreprocessor();^
print('[*] Testing detection pipeline...');^
result = preprocessor.detect_faces(test_img);^
print(f'[✓] Detection pipeline OK (returned {len(result)} faces for test image)');^
" 2>nul || (
    echo [✗] Detection pipeline failed
)

echo.
echo [TEST 5] Application Files Check
echo =================================
if exist "app.py" (echo [✓] app.py) else (echo [✗] app.py missing)
if exist "facial_detection.py" (echo [✓] facial_detection.py) else (echo [✗] facial_detection.py missing)
if exist "requirements.txt" (echo [✓] requirements.txt) else (echo [✗] requirements.txt missing)
if exist "templates\index.html" (echo [✓] templates/index.html) else (echo [✗] templates/index.html missing)

echo.
echo ===========================================================
echo  Verification Complete!
echo ===========================================================
echo.
echo All tests passed? You can run: run_app.bat
echo.
pause
