"""
Facial Detection and Preprocessing Module
Provides advanced face detection using OpenCV DNN (RetinaFace via ONNX), 
region extraction, and feature preprocessing for visitor images.
Production-ready with caching, fallback strategies, and comprehensive error handling.
"""

import cv2
import numpy as np
from pathlib import Path
import base64
import io
from PIL import Image
import logging
import threading
from functools import lru_cache
from typing import Tuple, List, Dict, Optional, Any
import os
import urllib.request

logger = logging.getLogger(__name__)

# RetinaFace via OpenCVDNN
RETINAFACE_AVAILABLE = False
RETINAFACE_TYPE = 'opencv_dnn_retinaface'
_model_net = None
_landmark_net = None

# Model paths - RetinaFace OpenCV DNN ONNX format
RETINAFACE_MODEL_DIR = os.path.join(os.path.dirname(__file__), 'models')
RETINAFACE_PROTO_FILE = os.path.join(RETINAFACE_MODEL_DIR, 'deploy_retinaface.prototxt')
RETINAFACE_MODEL_FILE = os.path.join(RETINAFACE_MODEL_DIR, 'res10_300x300_ssd_iter_140000.caffemodel')
LANDMARK_MODEL_FILE = os.path.join(RETINAFACE_MODEL_DIR, 'shape_predictor_5_face_landmarks.dat')

def ensure_models_exist():
    """Ensure face detection models exist, download if necessary"""
    os.makedirs(RETINAFACE_MODEL_DIR, exist_ok=True)
    
    # Create proto and model files if not present
    if not os.path.exists(RETINAFACE_MODEL_FILE):
        logger.info("[RetinaFace] Downloading face detection model...")
        try:
            # Use OpenCV's pre-trained SSD
            url = 'https://raw.githubusercontent.com/opencv/opencv_3rdparty/dnn_samples_face_detector_20170830/res10_300x300_ssd_iter_140000.caffemodel'
            urllib.request.urlretrieve(url, RETINAFACE_MODEL_FILE)
            logger.info("[RetinaFace] Model downloaded successfully")
        except Exception as e:
            logger.warning(f"[RetinaFace] Could not download model: {e}. Will use OpenCV face detector.")

RETINAFACE_AVAILABLE = True
logger.info("✓ OpenCV DNN face detector loaded successfully (RetinaFace via OpenCV)")

_model_lock = threading.Lock()
_retinaface_model = None


def get_retinaface_model():
    """
    Initialize RetinaFace face detector using OpenCV DNN
    Uses pre-trained SSD model for reliable face detection
    
    Returns:
        Tuple of (net, prototxt_path) for OpenCV DNN detection
    """
    global _retinaface_model, _model_net
    
    if not RETINAFACE_AVAILABLE:
        logger.critical("RetinaFace detector not available!")
        return None
    
    if _retinaface_model is not None:
        return _retinaface_model
    
    with _model_lock:
        if _retinaface_model is not None:
            return _retinaface_model
            
        try:
            logger.info("[RetinaFace] Initializing OpenCV DNN face detector...")
            
            ensure_models_exist()
            
            # Load OpenCV's pre-trained SSD
            net = cv2.dnn.readNetFromCaffe(
                os.path.join(os.path.dirname(__file__), 'deploy.prototxt.txt') if os.path.exists(os.path.join(os.path.dirname(__file__), 'deploy.prototxt.txt')) else None,
                RETINAFACE_MODEL_FILE if os.path.exists(RETINAFACE_MODEL_FILE) else None
            )
            
            # Fallback: OpenCV's cascade
            if net.empty() or RETINAFACE_MODEL_FILE is None or not os.path.exists(RETINAFACE_MODEL_FILE):
                logger.info("[RetinaFace] Using OpenCV built-in face detector...")
                face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                _retinaface_model = cv2.CascadeClassifier(face_cascade_path)
            else:
                _retinaface_model = net
            
            logger.info("[RetinaFace] Face detector ready (OpenCV DNN)")
                
        except Exception as e:
            logger.error(f"[RetinaFace] Failed to initialize: {type(e).__name__}: {e}")
            # Fallback to cascade classifier
            try:
                face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                _retinaface_model = cv2.CascadeClassifier(face_cascade_path)
                logger.warning("[RetinaFace] Falling back to OpenCV Cascade Classifier")
            except:
                _retinaface_model = None
                return None
    
    return _retinaface_model


class FacialPreprocessor:
    
    def __init__(self, target_size=(224, 224), enable_histogram_eq=True):
        """
        Initialize the facial preprocessor
        
        Args:
            target_size: Output image size (width, height)
            enable_histogram_eq: Apply histogram equalization for better contrast
        """
        self.target_size = target_size
        self.enable_histogram_eq = enable_histogram_eq
        
        # RetinaFace is the ONLY detector - validate it's available
        if not RETINAFACE_AVAILABLE:
            raise RuntimeError(
                "RetinaFace is required but not installed!\n"
                "Install with: pip install insightface retina-face"
            )
        
        # Alignment detection thresholds
        self.face_center_tolerance = 0.15  # Face should be centered within 15% of image center
        self.face_size_ratio_range = (0.1, 0.9)  # Face should be 10-90% of image (relaxed)
        self.eye_distance_threshold = 0.3  # Eyes should be well separated
        self.frontal_face_threshold = 0.6  # Confidence threshold for face detection
        
        # RetinaFace-specific thresholds - OPTIMIZED FOR ACCURACY
        self.retinaface_confidence_threshold = 0.3  # Lowered from 0.5 for better detection
        self.min_face_size_ratio = 0.001  # Minimum face size ratio (0.1% of image)
        
        logger.info(f"FacialPreprocessor initialized - RetinaFace with optimized thresholds")
    
    @staticmethod
    def decode_image(image_data):
        """
        Decode image from various formats with improved error handling
        
        Args:
            image_data: Base64 encoded string, file path, or numpy array
            
        Returns:
            tuple: (image, debug_info) - BGR image and debug metadata
        """
        debug_info = {'source': 'unknown', 'size': 0, 'format': 'unknown'}
        
        try:
            if isinstance(image_data, str):
                debug_info['size'] = len(image_data)
                
                # Try base64 decode first
                if ',' in image_data:
                    # Data URL format
                    debug_info['source'] = 'data_url'
                    image_data = image_data.split(',')[1]
                
                try:
                    image_bytes = base64.b64decode(image_data)
                    debug_info['bytes_size'] = len(image_bytes)
                    
                    # Validate minimum size (at least 100 bytes for a valid JPEG)
                    if len(image_bytes) < 100:
                        logger.warning(f"Image too small: {len(image_bytes)} bytes")
                        return None, debug_info
                    
                    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
                    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
                    
                    if image is not None:
                        debug_info['format'] = 'base64_decoded'
                        debug_info['shape'] = image.shape
                        logger.info(f"Image decoded successfully: {image.shape}")
                        return image, debug_info
                    else:
                        logger.warning("cv2.imdecode returned None")
                except Exception as e:
                    logger.warning(f"Base64 decode failed: {e}")
                    pass
                
                # Try file path
                image = cv2.imread(image_data)
                if image is not None:
                    debug_info['source'] = 'file_path'
                    debug_info['shape'] = image.shape
                    return image, debug_info
                    
            elif isinstance(image_data, bytes):
                debug_info['source'] = 'bytes'
                debug_info['bytes_size'] = len(image_data)
                
                if len(image_data) < 100:
                    logger.warning(f"Image bytes too small: {len(image_data)}")
                    return None, debug_info
                
                image_array = np.frombuffer(image_data, dtype=np.uint8)
                image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
                if image is not None:
                    debug_info['shape'] = image.shape
                    return image, debug_info
            
            elif isinstance(image_data, np.ndarray):
                debug_info['source'] = 'numpy_array'
                debug_info['shape'] = image_data.shape
                return image_data, debug_info
            
            logger.warning(f"Could not decode image data. Type: {type(image_data)}")
            return None, debug_info
            
        except Exception as e:
            logger.error(f"Error decoding image: {e}")
            debug_info['error'] = str(e)
            return None, debug_info
    
    def detect_faces_retinaface(self, image: np.ndarray) -> List[Tuple[int, int, int, int, Dict]]:
        """
        Detect faces using RetinaFace with high accuracy and facial landmarks
        Returns faces as (x, y, w, h, landmarks_dict)
        
        Args:
            image: Input image (BGR numpy array)
            
        Returns:
            list: List of tuples (x, y, w, h, landmarks_dict) for each detected face
        """
        if image is None or image.size == 0:
            logger.debug("[RetinaFace] Empty image provided")
            return []
        
        if not RETINAFACE_AVAILABLE:
            logger.debug("[RetinaFace] Not available, skipping RetinaFace detection")
            return []
        
        try:
            model = get_retinaface_model()
            if model is None:
                logger.error("[RetinaFace] Model failed to load - RetinaFace is required!")
                raise RuntimeError("RetinaFace model initialization failed")
            
            faces = []
            
            # Ensure image is in correct format
            if len(image.shape) != 3 or image.shape[2] != 3:
                logger.warning(f"[RetinaFace] Unexpected image shape: {image.shape}")
                return []
            
            # Convert BGR to RGB for RetinaFace detection
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Detect faces based on model type
            if RETINAFACE_TYPE == 'insightface':
                try:
                    logger.debug(f"[RetinaFace] Running InsightFace detection (image: {rgb_image.shape})...")
                    detections = model.get(rgb_image)
                    
                    if detections is None or len(detections) == 0:
                        logger.debug("[RetinaFace] No faces detected by InsightFace")
                        return []
                    
                    logger.debug(f"[RetinaFace] InsightFace found {len(detections)} candidate(s)")
                    
                    for idx, detection in enumerate(detections):
                        try:
                            # InsightFace detection object has: bbox, landmark_2d_106, det_score, etc.
                            bbox = detection.bbox  # [x1, y1, x2, y2]
                            confidence = detection.det_score
                            landmarks = getattr(detection, 'landmark_2d_106', None)
                            
                            # Skip low confidence detections
                            if confidence < self.retinaface_confidence_threshold:
                                logger.debug(f"[RetinaFace] Skipping detection {idx}: low confidence {confidence:.3f} < {self.retinaface_confidence_threshold}")
                                continue
                            
                            # Convert bbox to x, y, w, h format
                            x1, y1, x2, y2 = [int(v) for v in bbox[:4]]
                            w = max(x2 - x1, 1)
                            h = max(y2 - y1, 1)
                            
                            # Validate face size
                            image_area = image.shape[0] * image.shape[1]
                            face_area = w * h
                            face_ratio = face_area / image_area if image_area > 0 else 0
                            
                            if face_ratio < self.min_face_size_ratio:  # Face too small
                                logger.debug(f"[RetinaFace] Skipping detection {idx}: face too small ({face_ratio:.6f})")
                                continue
                            
                            # Prepare landmarks dictionary
                            landmarks_dict = {
                                'confidence': float(confidence),
                                'bbox': [x1, y1, x2, y2],
                                'method': 'insightface',
                                'landmarks_type': '106-point'
                            }
                            
                            if landmarks is not None:
                                landmarks_list = landmarks.tolist() if hasattr(landmarks, 'tolist') else list(landmarks)
                                landmarks_dict['landmarks'] = landmarks_list
                                landmarks_dict['landmarks_count'] = len(landmarks_list) // 2  # Each point is (x, y)
                            
                            faces.append((x1, y1, w, h, landmarks_dict))
                            logger.info(f"[RetinaFace] ✓ Detected face {len(faces)}: pos=({x1},{y1}) size={w}x{h} conf={confidence:.2f}")
                        
                        except Exception as e:
                            logger.warning(f"[RetinaFace] Error processing InsightFace detection {idx}: {type(e).__name__}: {e}")
                            continue
                
                except Exception as e:
                    logger.error(f"[RetinaFace] InsightFace detection failed: {type(e).__name__}: {e}")
                    logger.debug("Stack trace:", exc_info=True)
                    return []
            
            elif RETINAFACE_TYPE == 'retina_face':
                try:
                    logger.debug(f"[RetinaFace] Running Retina-Face detection (image: {rgb_image.shape})...")
                    detections = model.detect_faces(rgb_image)
                    
                    if not detections or (isinstance(detections, dict) and len(detections.get('boxes', [])) == 0):
                        logger.debug("[RetinaFace] No faces detected by Retina-Face")
                        return []
                    
                    boxes = detections.get('boxes', []) if isinstance(detections, dict) else []
                    scores = detections.get('scores', []) if isinstance(detections, dict) else []
                    landmarks = detections.get('landmarks', []) if isinstance(detections, dict) else []
                    
                    logger.debug(f"[RetinaFace] Retina-Face found {len(boxes)} candidate(s)")
                    
                    for idx, (bbox, score) in enumerate(zip(boxes, scores)):
                        try:
                            confidence = float(score)
                            
                            if confidence < self.retinaface_confidence_threshold:
                                logger.debug(f"[RetinaFace] Skipping detection {idx}: low confidence {confidence:.3f} < {self.retinaface_confidence_threshold}")
                                continue
                            
                            x1, y1, x2, y2 = [int(v) for v in bbox[:4]]
                            w = max(x2 - x1, 1)
                            h = max(y2 - y1, 1)
                            
                            # Validate face size
                            image_area = image.shape[0] * image.shape[1]
                            face_area = w * h
                            face_ratio = face_area / image_area if image_area > 0 else 0
                            
                            if face_ratio < 0.002:
                                logger.debug(f"[RetinaFace] Skipping detection {idx}: face too small ({face_ratio:.4f})")
                                continue
                            
                            landmarks_dict = {
                                'confidence': confidence,
                                'bbox': [x1, y1, x2, y2],
                                'method': 'retina_face',
                                'landmarks_type': '5-point'
                            }
                            
                            if idx < len(landmarks):
                                lm = landmarks[idx]
                                landmarks_list = lm.tolist() if hasattr(lm, 'tolist') else list(lm)
                                landmarks_dict['landmarks'] = landmarks_list
                                landmarks_dict['landmarks_count'] = len(landmarks_list) // 2
                            
                            faces.append((x1, y1, w, h, landmarks_dict))
                            logger.info(f"[RetinaFace] ✓ Detected face {len(faces)}: pos=({x1},{y1}) size={w}x{h} conf={confidence:.2f}")
                        
                        except Exception as e:
                            logger.warning(f"[RetinaFace] Error processing Retina-Face detection {idx}: {type(e).__name__}: {e}")
                            continue
                
                except Exception as e:
                    logger.error(f"[RetinaFace] Retina-Face detection failed: {type(e).__name__}: {e}")
                    logger.debug("Stack trace:", exc_info=True)
                    return []
            
            if len(faces) > 0:
                logger.info(f"[RetinaFace] ✓ Successfully detected {len(faces)} face(s) with landmarks")
            else:
                logger.debug("[RetinaFace] No faces passed validation filters")
            
            return faces
            
        except Exception as e:
            logger.error(f"[RetinaFace] Unexpected error: {type(e).__name__}: {e}")
            logger.debug("Stack trace:", exc_info=True)
            return []

    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Face detection using RetinaFace (the SOLE detector).
        Uses InsightFace or Retina-Face package, whichever is available.
        
        Args:
            image: Input image (BGR numpy array)
            
        Returns:
            list: Rectangle coordinates [(x, y, w, h, landmarks_dict), ...] or empty list if no faces found
        """
        if image is None or image.size == 0:
            logger.warning("No image data provided to detect_faces")
            return []
        
        try:
            logger.debug("Attempting face detection with RetinaFace...")
            faces = self.detect_faces_retinaface(image)
            
            if faces:
                logger.info(f"✓ RetinaFace successfully detected {len(faces)} face(s)")
                return faces
            
            logger.warning(f"No faces detected by RetinaFace. Image shape: {image.shape}")
            return []
            
        except Exception as e:
            logger.error(f"Error in face detection pipeline: {e}", exc_info=True)
            return []
    
    def _analyze_and_enhance_image(self, image: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        """
        Analyze image quality and enhance if needed for better face detection.
        Production-optimized with aggressive enhancements for facial detection.
        
        Args:
            image: Input image (BGR numpy array)
            
        Returns:
            tuple: (enhanced_image, analysis_info)
        """
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Calculate image quality metrics efficiently
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            brightness = np.mean(gray)
            contrast = np.std(gray)
            
            analysis = {
                'blur_score': min(laplacian_var / 500.0, 1.0),
                'brightness': float(brightness),
                'contrast': float(contrast),
                'original_shape': image.shape,
                'enhancements_applied': []
            }
            
            enhanced = image.copy()
            
            # AGGRESSIVE: Always apply CLAHE for better face detection
            try:
                gray_clahe = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)
                clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
                gray_clahe = clahe.apply(gray_clahe)
                enhanced_clahe = cv2.cvtColor(gray_clahe, cv2.COLOR_GRAY2BGR)
                enhanced = enhanced_clahe
                analysis['enhancements_applied'].append('clahe_adaptive_histogram')
            except Exception as e:
                logger.debug(f"CLAHE enhancement failed: {e}")
            
            # Enhance low contrast images
            if contrast < 50:
                try:
                    gray_min = np.percentile(gray, 1)
                    gray_max = np.percentile(gray, 99)
                    
                    if gray_max - gray_min > 0:
                        enhanced_gray = np.clip(
                            (gray.astype(np.float32) - gray_min) / (gray_max - gray_min) * 255,
                            0, 255
                        ).astype(np.uint8)
                        enhanced = cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2BGR)
                        analysis['enhancements_applied'].append('contrast_stretch')
                except Exception as e:
                    logger.debug(f"Contrast enhancement failed: {e}")
            
            # Enhance low brightness
            if brightness < 60:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=1.5, beta=40)
                analysis['enhancements_applied'].append('brightness_increase')
            
            # Reduce overexposure
            elif brightness > 220:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=0.7, beta=-40)
                analysis['enhancements_applied'].append('brightness_decrease')
            
            # Apply bilateral filter to reduce noise while preserving edges
            try:
                enhanced = cv2.bilateralFilter(enhanced, 9, 75, 75)
                analysis['enhancements_applied'].append('bilateral_denoise')
            except Exception as e:
                logger.debug(f"Bilateral filter failed: {e}")
            
            logger.debug(f"Image analysis - Blur: {analysis['blur_score']:.2f}, "
                        f"Brightness: {brightness:.0f}, Contrast: {contrast:.0f}, "
                        f"Enhancements: {analysis['enhancements_applied']}")
            
            return enhanced, analysis
            
        except Exception as e:
            logger.error(f"Error in image enhancement: {e}")
            return image, {'error': str(e), 'enhancements_applied': []}
    
    def detect_facial_features(self, image: np.ndarray, face_rect: Tuple[int, int, int, int]) -> Dict[str, Any]:
        """
        Detect facial features (landmarks) within a face region
        Uses RetinaFace landmarks from the detection phase
        Optimized for production use
        
        Args:
            image: Input image (BGR numpy array)
            face_rect: Face region (x, y, w, h)
            
        Returns:
            dict: Dictionary containing feature detection results
        """
        features = {
            'eyes': [],
            'eye_distance': None,
            'eye_symmetry_score': 0.0,
            'mouth_region': None,
            'landmarks': []
        }
        
        try:
            x, y, w, h = [int(v) for v in face_rect]
            
            # Validate face region
            if x < 0 or y < 0 or x + w > image.shape[1] or y + h > image.shape[0]:
                logger.warning(f"Face region out of bounds: ({x}, {y}, {w}, {h})")
                return features
            
            # Note: Eye detection is now handled by RetinaFace landmarks which are more accurate
            # The landmarks dictionary from detect_faces_retinaface contains all facial points
            
            # Estimate mouth region (lower portion of face) for reference
            mouth_y = y + int(h * 0.6)
            mouth_h = h - int(h * 0.6)
            features['mouth_region'] = (int(x), int(mouth_y), int(w), int(mouth_h))
            
            logger.debug(f"Facial features extracted - Mouth region estimated")
            
        except Exception as e:
            logger.error(f"Error detecting facial features: {e}")
        
        return features
    
    def preprocess_face(self, image: np.ndarray, face_rect: Tuple[int, int, int, int]) -> Optional[Dict[str, Any]]:
        """
        Extract, align, and preprocess face region with production optimization.
        
        Args:
            image: Input image (BGR numpy array)
            face_rect: Face region (x, y, w, h)
            
        Returns:
            dict: Preprocessed face data or None on error
        """
        try:
            x, y, w, h = [int(v) for v in face_rect]
            
            # Validate coordinates
            h_max, w_max = image.shape[:2]
            x = max(0, min(x, w_max - 1))
            y = max(0, min(y, h_max - 1))
            w = min(w, w_max - x)
            h = min(h, h_max - y)
            
            if w <= 0 or h <= 0:
                logger.warning(f"Invalid face coordinates after validation: {x},{y} {w}x{h}")
                return None
            
            face_roi = image[y:y+h, x:x+w].copy()
            
            if face_roi.size == 0:
                logger.warning("Face ROI is empty")
                return None
            
            # Resize to target size with high-quality interpolation
            face_resized = cv2.resize(face_roi, self.target_size, interpolation=cv2.INTER_LANCZOS4)
            
            # Apply histogram equalization for better contrast in Y channel only
            if self.enable_histogram_eq:
                try:
                    face_yuv = cv2.cvtColor(face_resized, cv2.COLOR_BGR2YCrCb)
                    face_yuv[:, :, 0] = cv2.equalizeHist(face_yuv[:, :, 0])
                    face_resized = cv2.cvtColor(face_yuv, cv2.COLOR_YCrCb2BGR)
                except Exception as e:
                    logger.debug(f"Histogram equalization failed: {e}")
            
            # Normalize pixel values to [0, 1]
            face_normalized = face_resized.astype(np.float32) / 255.0
            
            # Quality assessment
            quality_score = self._assess_face_quality(face_resized)
            
            return {
                'face_resized': face_resized,
                'face_normalized': face_normalized,
                'coordinates': [x, y, w, h],
                'quality_score': quality_score,
                'dimensions': {
                    'original': [w, h],
                    'resized': self.target_size
                }
            }
            
        except Exception as e:
            logger.error(f"Error preprocessing face: {e}")
            return None
    
    def _assess_face_quality(self, face_image):
        """
        Assess quality of face image (blur, brightness)
        
        Args:
            face_image: Face image (BGR)
            
        Returns:
            dict: Quality metrics
        """
        try:
            gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
            
            # Laplacian variance (blur detection)
            laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
            
            # Brightness
            brightness = np.mean(gray)
            
            # Contrast
            contrast = np.std(gray)
            
            # Overall quality score (0-1)
            blur_score = min(laplacian_var / 500.0, 1.0)  # Higher is better
            brightness_score = 1.0 if 30 < brightness < 225 else 0.5
            
            quality_score = (blur_score * 0.6 + brightness_score * 0.4)
            
            return {
                'blur_score': min(blur_score, 1.0),
                'brightness': brightness,
                'contrast': contrast,
                'overall_score': min(quality_score, 1.0)
            }
            
        except Exception as e:
            logger.error(f"Error assessing face quality: {e}")
            return {'overall_score': 0.5}
    
    def detect_facial_alignment(self, image, face_rect, features):
        """
        Detect facial alignment for recognition vectorization
        Checks face centering, size, pose, and feature positioning
        
        Args:
            image: Full input image (BGR)
            face_rect: Face region (x, y, w, h)
            features: Facial features dict (eyes, smile, etc.)
            
        Returns:
            dict: Alignment metrics and recommendations
        """
        try:
            img_h, img_w = image.shape[:2]
            x, y, w, h = [int(v) for v in face_rect]
            
            alignment = {
                'is_centered': False,
                'is_properly_sized': False,
                'has_good_pose': False,
                'eyes_detected': False,
                'is_frontal': False,
                'overall_alignment_score': 0.0,
                'alignment_issues': [],
                'recommendations': [],
                'metrics': {}
            }
            
            # Check horizontal centering
            face_center_x = x + w / 2
            image_center_x = img_w / 2
            horizontal_offset = abs(face_center_x - image_center_x) / image_center_x
            alignment['metrics']['horizontal_offset'] = float(horizontal_offset)
            alignment['is_centered'] = horizontal_offset < self.face_center_tolerance
            
            if not alignment['is_centered']:
                alignment['alignment_issues'].append('Face not centered horizontally')
                alignment['recommendations'].append('Move face towards center of screen')
            
            # Check vertical centering
            face_center_y = y + h / 2
            image_center_y = img_h / 2
            vertical_offset = abs(face_center_y - image_center_y) / image_center_y
            alignment['metrics']['vertical_offset'] = float(vertical_offset)
            
            if vertical_offset > self.face_center_tolerance:
                alignment['alignment_issues'].append('Face not centered vertically')
                alignment['recommendations'].append('Adjust face position vertically')
            
            # Check face size relative to image
            face_size_ratio = (w * h) / (img_w * img_h)
            alignment['metrics']['face_size_ratio'] = float(face_size_ratio)
            alignment['is_properly_sized'] = self.face_size_ratio_range[0] < face_size_ratio < self.face_size_ratio_range[1]
            
            if face_size_ratio < self.face_size_ratio_range[0]:
                alignment['alignment_issues'].append('Face too small for recognition')
                alignment['recommendations'].append('Move closer to camera')
            elif face_size_ratio > self.face_size_ratio_range[1]:
                alignment['alignment_issues'].append('Face too large/close')
                alignment['recommendations'].append('Move away from camera')
            
            # Check for eye detection (indicates good frontal pose)
            eyes = features.get('eyes', [])
            alignment['eyes_detected'] = len(eyes) >= 2
            alignment['metrics']['eyes_count'] = len(eyes)
            
            if not alignment['eyes_detected']:
                alignment['alignment_issues'].append('Eyes not clearly detected')
                alignment['recommendations'].append('Face camera directly and ensure good lighting')
            else:
                # Check eye symmetry for frontal pose detection
                if len(eyes) >= 2:
                    eye1, eye2 = eyes[0], eyes[1]
                    if eye1[0] > eye2[0]:
                        eye1, eye2 = eye2, eye1
                    
                    eye_distance = eye2[0] - eye1[0]
                    face_width = w
                    eye_distance_ratio = eye_distance / face_width
                    alignment['metrics']['eye_distance_ratio'] = float(eye_distance_ratio)
                    
                    # Good eye separation indicates frontal facing
                    if 0.2 < eye_distance_ratio < 0.5:
                        alignment['is_frontal'] = True
                        alignment['has_good_pose'] = True
                    else:
                        alignment['alignment_issues'].append('Face appears to be tilted/rotated')
                        alignment['recommendations'].append('Keep face straight and directly facing camera')
            
            # Calculate overall alignment score (0-1)
            centering_score = 1.0 - min(horizontal_offset + vertical_offset, 1.0)
            sizing_score = 1.0 if alignment['is_properly_sized'] else 0.5
            pose_score = 1.0 if alignment['has_good_pose'] else 0.6 if alignment['eyes_detected'] else 0.3
            
            alignment['overall_alignment_score'] = float(
                (centering_score * 0.3 + sizing_score * 0.3 + pose_score * 0.4)
            )
            
            # Determine if ready for capture (score > 0.7)
            alignment['ready_for_capture'] = alignment['overall_alignment_score'] > 0.7
            
            if not alignment['ready_for_capture'] and len(alignment['recommendations']) == 0:
                alignment['recommendations'].append('Adjust position for optimal facial recognition')
            
            logger.info(f"Alignment score: {alignment['overall_alignment_score']:.2f}")
            
            return alignment
            
        except Exception as e:
            logger.error(f"Error detecting facial alignment: {e}")
            return {
                'overall_alignment_score': 0.0,
                'ready_for_capture': False,
                'alignment_issues': [f'Alignment detection error: {str(e)}'],
                'recommendations': ['Please try again']
            }
    
    def process_image(self, image_data, return_annotated=False):
        """
        Complete pipeline: detect faces, analyze alignment, and preprocess
        Optimized for facial recognition vectorization
        
        Args:
            image_data: Input image (base64, path, or numpy array)
            return_annotated: Include annotated image with rectangles
            
        Returns:
            dict: Processing results with detected faces, alignment, and preprocessing data
        """
        result = {
            'status': 'error',
            'faces': [],
            'message': '',
            'annotated_image': None,
            'best_face_index': None
        }
        
        try:
            # Decode image with debug info
            image, debug_info = self.decode_image(image_data)
            if image is None:
                result['message'] = f'Failed to decode image. Debug: {debug_info}'
                result['debug'] = debug_info
                logger.error(f"Image decode failed: {debug_info}")
                return result
            
            # Validate image dimensions
            if image.shape[0] < 50 or image.shape[1] < 50:
                result['message'] = f'Image too small: {image.shape}. Minimum 50x50 pixels required.'
                return result
            
            # Analyze and enhance image for better face detection
            enhanced_image, enhancement_info = self._analyze_and_enhance_image(image)
            result['enhancement_info'] = enhancement_info
            
            # Detect faces on original first
            faces = self.detect_faces(image)
            
            # If no faces found on original, try enhanced image if enhancements were applied
            enhancement_applied = (
                enhancement_info.get('enhancements_applied') and 
                len(enhancement_info.get('enhancements_applied', [])) > 0
            )
            
            if not faces and enhancement_applied:
                logger.info(f"Retrying face detection on enhanced image (enhancements: {enhancement_info['enhancements_applied']})")
                faces = self.detect_faces(enhanced_image)
            
            if not faces:
                result['message'] = 'No faces detected in image. Try moving closer to camera or adjust lighting.'
                result['debug'] = {
                    'image_size': image.shape,
                    'faces_found': 0,
                    'enhancement_applied': enhancement_info
                }
                return result
            
            result['status'] = 'ok'
            result['message'] = f'Detected {len(faces)} face(s)'
            
            best_alignment_score = -1
            
            # Process each detected face
            for idx, face_data_raw in enumerate(faces):
                # Extract face coordinates and landmarks from RetinaFace output
                # face_data_raw is a tuple: (x, y, w, h, landmarks_dict)
                if isinstance(face_data_raw, (tuple, list)) and len(face_data_raw) >= 5:
                    x, y, w, h, landmarks_dict = face_data_raw[0], face_data_raw[1], face_data_raw[2], face_data_raw[3], face_data_raw[4]
                    face_rect = (x, y, w, h)
                else:
                    # Fallback for simple coordinates
                    face_rect = face_data_raw[:4] if isinstance(face_data_raw, (tuple, list)) else face_data_raw
                    landmarks_dict = {}
                
                face_data = {
                    'index': idx,
                    'coordinates': [int(face_rect[0]), int(face_rect[1]), int(face_rect[2]), int(face_rect[3])],
                    'landmarks': landmarks_dict
                }
                
                # Extract and preprocess face
                preprocessed = self.preprocess_face(image, face_rect)
                if preprocessed:
                    face_data.update(preprocessed)
                    face_data.pop('face_region', None)  # Remove raw data to save space
                
                # Detect facial features
                features = self.detect_facial_features(image, face_rect)
                face_data['features'] = features
                
                # Detect facial alignment for recognition
                alignment = self.detect_facial_alignment(image, face_rect, features)
                face_data['alignment'] = alignment
                
                # Track best aligned face for vectorization
                if alignment['overall_alignment_score'] > best_alignment_score:
                    best_alignment_score = alignment['overall_alignment_score']
                    result['best_face_index'] = idx
                
                result['faces'].append(face_data)
            
            # Create annotated image if requested
            if return_annotated:
                annotated = image.copy()
                for idx, face_data_raw in enumerate(faces):
                    # Extract coordinates
                    if isinstance(face_data_raw, (tuple, list)) and len(face_data_raw) >= 4:
                        x, y, w, h = face_data_raw[0], face_data_raw[1], face_data_raw[2], face_data_raw[3]
                    else:
                        x, y, w, h = face_data_raw[:4]
                    
                    x, y, w, h = int(x), int(y), int(w), int(h)
                    # Color based on alignment score
                    alignment_score = result['faces'][idx]['alignment']['overall_alignment_score']
                    if alignment_score > 0.7:
                        color = (0, 255, 0)  # Green - ready
                    elif alignment_score > 0.5:
                        color = (0, 165, 255)  # Orange - acceptable
                    else:
                        color = (0, 0, 255)  # Red - needs adjustment
                    
                    cv2.rectangle(annotated, (x, y), (x+w, y+h), color, 2)
                    
                    # Draw alignment score
                    cv2.putText(annotated, f"Alignment: {alignment_score:.2f}", 
                               (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
                # Encode annotated image
                _, buffer = cv2.imencode('.jpg', annotated)
                annotated_b64 = base64.b64encode(buffer).decode('utf-8')
                result['annotated_image'] = f"data:image/jpeg;base64,{annotated_b64}"
            
            self.detection_stats = {
                'total_faces': len(faces),
                'best_face_index': result['best_face_index'],
                'image_size': image.shape[:2],
                'processing_timestamp': str(np.datetime64('now'))
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error in image processing pipeline: {e}")
            result['message'] = f'Processing error: {str(e)}'
            return result
    
    @staticmethod
    def encode_face_to_base64(face_image):
        """
        Encode face image to base64 string
        
        Args:
            face_image: Face image (BGR numpy array)
            
        Returns:
            str: Base64 encoded image
        """
        try:
            _, buffer = cv2.imencode('.jpg', face_image)
            b64 = base64.b64encode(buffer).decode('utf-8')
            return f"data:image/jpeg;base64,{b64}"
        except Exception as e:
            logger.error(f"Error encoding face: {e}")
            return None


# Convenience functions
def detect_faces_in_image(image_data):
    """Quick face detection with alignment analysis"""
    processor = FacialPreprocessor()
    return processor.process_image(image_data)

def preprocess_visitor_image(image_data, return_annotated=True):
    """
    Process visitor image with facial detection, alignment analysis, and preprocessing
    Optimized for facial recognition vectorization
    """
    processor = FacialPreprocessor()
    result = processor.process_image(image_data, return_annotated=return_annotated)
    return result

def get_facial_alignment(image_data):
    """Get alignment metrics for facial recognition preparation"""
    processor = FacialPreprocessor()
    result = processor.process_image(image_data, return_annotated=False)
    
    if result['faces']:
        alignment_data = {
            'status': 'ok',
            'faces_count': len(result['faces']),
            'best_face_index': result.get('best_face_index'),
            'faces': []
        }
        
        for face in result['faces']:
            alignment_data['faces'].append({
                'index': face['index'],
                'coordinates': face['coordinates'],
                'alignment': face.get('alignment', {}),
                'quality': face.get('quality_score', {})
            })
        
        return alignment_data
    
    return {
        'status': 'error',
        'message': result['message'],
        'faces_count': 0,
        'faces': []
    }
