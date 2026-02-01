#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Virtual Environment Verification Script
Verifies all required packages are installed and functional
"""

import sys
import subprocess
import os

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'

def check_python_version():
    """Check Python version"""
    print("=" * 70)
    print("PYTHON ENVIRONMENT VERIFICATION")
    print("=" * 70)
    print(f"\n[OK] Python Version: {sys.version}")
    print(f"[OK] Python Executable: {sys.executable}")
    return True

def verify_imports():
    """Verify all critical imports"""
    packages = {
        'Flask': 'Flask==2.3.3',
        'flask': 'Flask',
        'cv2': 'opencv-python==4.8.1.78',
        'numpy': 'numpy==1.24.3',
        'PIL': 'Pillow==10.0.0',
        'torch': 'torch==2.0.1',
        'tensorflow': 'tensorflow==2.13.0',
        'keras': 'keras==2.13.1',
        'requests': 'requests==2.31.0',
        'retinaface_py': 'retinaface-py==0.0.2',
    }
    
    print("\n" + "=" * 70)
    print("CHECKING PACKAGE IMPORTS")
    print("=" * 70)
    
    failed = []
    for module, package in packages.items():
        try:
            __import__(module)
            print(f"✓ {module:20s} - OK ({package})")
        except ImportError as e:
            print(f"✗ {module:20s} - FAILED: {str(e)}")
            failed.append((module, package))
    
    return len(failed) == 0, failed

def verify_versions():
    """Verify package versions"""
    print("\n" + "=" * 70)
    print("PACKAGE VERSIONS")
    print("=" * 70)
    
    try:
        import numpy
        print(f"✓ NumPy:              {numpy.__version__}")
    except:
        print("✗ NumPy: Not installed")
    
    try:
        import cv2
        print(f"✓ OpenCV:             {cv2.__version__}")
    except:
        print("✗ OpenCV: Not installed")
    
    try:
        import PIL
        print(f"✓ Pillow:             {PIL.__version__}")
    except:
        print("✗ Pillow: Not installed")
    
    try:
        import torch
        print(f"✓ PyTorch:            {torch.__version__}")
    except:
        print("✗ PyTorch: Not installed")
    
    try:
        import tensorflow
        print(f"✓ TensorFlow:         {tensorflow.__version__}")
    except:
        print("✗ TensorFlow: Not installed")
    
    try:
        import keras
        print(f"✓ Keras:              {keras.__version__}")
    except:
        print("✗ Keras: Not installed")
    
    try:
        import requests
        print(f"✓ Requests:           {requests.__version__}")
    except:
        print("✗ Requests: Not installed")
    
    try:
        import flask
        print(f"✓ Flask:              {flask.__version__}")
    except:
        print("✗ Flask: Not installed")

def test_facial_detection_imports():
    """Test facial detection specific imports"""
    print("\n" + "=" * 70)
    print("FACIAL DETECTION IMPORTS")
    print("=" * 70)
    
    try:
        import cv2
        cascades_path = cv2.data.haarcascades
        print(f"✓ Haar Cascades Path: {cascades_path}")
        
        face_cascade = cv2.CascadeClassifier(
            f"{cascades_path}haarcascade_frontalface_default.xml"
        )
        if not face_cascade.empty():
            print("✓ Face Cascade Classifier: Loaded successfully")
        else:
            print("✗ Face Cascade Classifier: Failed to load")
            
    except Exception as e:
        print(f"✗ OpenCV setup failed: {str(e)}")
    
    try:
        from retinaface_py import RetinaFace
        print("✓ RetinaFace: Available")
    except Exception as e:
        print(f"✗ RetinaFace: {str(e)}")

def test_app_imports():
    """Test application-level imports"""
    print("\n" + "=" * 70)
    print("APPLICATION IMPORTS")
    print("=" * 70)
    
    try:
        from flask import Flask
        print("✓ Flask Flask class: OK")
    except Exception as e:
        print(f"✗ Flask: {str(e)}")
    
    try:
        import sqlite3
        print("✓ SQLite3: OK (built-in)")
    except Exception as e:
        print(f"✗ SQLite3: {str(e)}")
    
    try:
        import logging
        print("✓ Logging: OK (built-in)")
    except Exception as e:
        print(f"✗ Logging: {str(e)}")
    
    try:
        import json
        print("✓ JSON: OK (built-in)")
    except Exception as e:
        print(f"✗ JSON: {str(e)}")
    
    try:
        import base64
        print("✓ Base64: OK (built-in)")
    except Exception as e:
        print(f"✗ Base64: {str(e)}")

def main():
    """Run all verifications"""
    check_python_version()
    
    imports_ok, failed = verify_imports()
    verify_versions()
    test_facial_detection_imports()
    test_app_imports()
    
    print("\n" + "=" * 70)
    print("VERIFICATION SUMMARY")
    print("=" * 70)
    
    if imports_ok:
        print("\n✓ ALL PACKAGES VERIFIED SUCCESSFULLY!")
        print("\nYour virtual environment is ready to use.")
        print("\nTo start the application:")
        print("  1. Activate: .venv\\Scripts\\Activate.ps1")
        print("  2. Run: python app.py")
        print("  3. Visit: http://localhost:5000")
        return 0
    else:
        print(f"\n✗ {len(failed)} package(s) failed verification:")
        for module, package in failed:
            print(f"  - {module} ({package})")
        print("\nTry reinstalling failed packages:")
        print(f"  pip install {' '.join([p[1] for p in failed])}")
        return 1

if __name__ == '__main__':
    sys.exit(main())
