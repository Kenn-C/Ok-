"""
Facial Detection and Preprocessing Module
Uses OpenCV for robust face detection as the sole detector.
Production-ready with comprehensive error handling and preprocessing.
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

logger = logging.getLogger(__name__)

# Face Detection - PRIMARY AND ONLY DETECTOR
RETINAFACE_AVAILABLE = True
RETINAFACE_TYPE = 'opencv_cascade'
_face_cascade = None
_model_lock = threading.Lock()

def get_retinaface_model():
    """Load face cascade classifier"""
    global _face_cascade
    
    if _face_cascade is not None:
        return _face_cascade
    
    with _model_lock:
        if _face_cascade is not None:
            return _face_cascade
        
        try:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            _face_cascade = cv2.CascadeClassifier(cascade_path)
            
            if _face_cascade.empty():
                logger.error("Failed to load face cascade")
                return None
            
            logger.info("✓ Face detector loaded successfully")
            return _face_cascade
        except Exception as e:
            logger.error(f"Error loading cascade: {e}")
            return None


class FacialPreprocessor:
    """Facial detection and preprocessing for face recognition vectorization"""
    
    def __init__(self):
        self.retinaface_confidence_threshold = 0.3
        self.min_face_size_ratio = 0.001
        self.face_size_ratio_range = (0.1, 0.9)
        
    def _decode_image(self, image_data) -> Tuple[Optional[np.ndarray], Dict[str, Any]]:
        """Decode image from various formats"""
        debug_info = {'decode_method': None}
        
        try:
            if isinstance(image_data, str):
                # Base64 encoded image
                try:
                    image_data_bytes = base64.b64decode(image_data)
                    nparr = np.frombuffer(image_data_bytes, np.uint8)
                    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    debug_info['decode_method'] = 'base64'
                    debug_info['shape'] = image.shape if image is not None else None
                    return image, debug_info
                except Exception as e:
                    logger.error(f"Base64 decode error: {e}")
                    return None, debug_info
                    
            elif isinstance(image_data, bytes):
                nparr = np.frombuffer(image_data, np.uint8)
                image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                debug_info['decode_method'] = 'bytes'
                debug_info['shape'] = image.shape if image is not None else None
                return image, debug_info
                
            elif isinstance(image_data, np.ndarray):
                debug_info['decode_method'] = 'numpy'
                debug_info['shape'] = image_data.shape
                return image_data, debug_info
            
            return None, debug_info
        except Exception as e:
            logger.error(f"Error decoding image: {e}")
            debug_info['error'] = str(e)
            return None, debug_info
    
    def detect_faces_retinaface(self, image: np.ndarray) -> List[Tuple[int, int, int, int, Dict]]:
        """Detect faces using OpenCV cascade classifier"""
        if image is None or image.size == 0:
            logger.debug("Empty image provided")
            return []
        
        try:
            model = get_retinaface_model()
            if model is None:
                return []
            
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            faces_detected = model.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))
            
            faces = []
            for (x, y, w, h) in faces_detected:
                # Validate face size
                image_area = image.shape[0] * image.shape[1]
                face_area = w * h
                face_ratio = face_area / image_area if image_area > 0 else 0
                
                if face_ratio < self.min_face_size_ratio:
                    continue
                
                if not (self.face_size_ratio_range[0] <= face_ratio <= self.face_size_ratio_range[1]):
                    continue
                
                landmarks_dict = {
                    'confidence': 0.85,
                    'bbox': [x, y, x+w, y+h],
                    'method': 'opencv_cascade',
                    'landmarks_type': 'none'
                }
                
                faces.append((x, y, w, h, landmarks_dict))
                logger.info(f"✓ Detected face: pos=({x},{y}) size={w}x{h}")
            
            return faces
            
        except Exception as e:
            logger.error(f"Face detection error: {e}")
            return []
    
    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int, Dict]]:
        """Detect faces"""
        if image is None or image.size == 0:
            return []
        
        try:
            faces = self.detect_faces_retinaface(image)
            if faces:
                logger.info(f"✓ Successfully detected {len(faces)} face(s)")
            return faces
        except Exception as e:
            logger.error(f"Error in face detection: {e}")
            return []
    
    def _analyze_and_enhance_image(self, image: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
        """Analyze and enhance image for better detection"""
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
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
            
            # CLAHE enhancement
            try:
                gray_clahe = cv2.cvtColor(enhanced, cv2.COLOR_BGR2GRAY)
                clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
                gray_clahe = clahe.apply(gray_clahe)
                enhanced_clahe = cv2.cvtColor(gray_clahe, cv2.COLOR_GRAY2BGR)
                enhanced = enhanced_clahe
                analysis['enhancements_applied'].append('clahe_adaptive_histogram')
            except:
                pass
            
            # Contrast enhancement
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
                except:
                    pass
            
            # Brightness adjustment
            if brightness < 60:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=1.5, beta=40)
                analysis['enhancements_applied'].append('brightness_increase')
            elif brightness > 220:
                enhanced = cv2.convertScaleAbs(enhanced, alpha=0.7, beta=-40)
                analysis['enhancements_applied'].append('brightness_decrease')
            
            # Bilateral filter (denoise)
            try:
                enhanced = cv2.bilateralFilter(enhanced, 9, 75, 75)
                analysis['enhancements_applied'].append('bilateral_denoise')
            except:
                pass
            
            logger.debug(f"Image analysis - Blur: {analysis['blur_score']:.2f}, Brightness: {brightness:.0f}, Contrast: {contrast:.0f}, Enhancements: {analysis['enhancements_applied']}")
            
            return enhanced, analysis
            
        except Exception as e:
            logger.error(f"Error in image enhancement: {e}")
            return image, {'error': str(e), 'enhancements_applied': []}
    
    def detect_facial_features(self, image: np.ndarray, face_rect: Tuple[int, int, int, int]) -> Dict[str, Any]:
        """Extract facial features"""
        try:
            x, y, w, h = face_rect
            face_region = image[y:y+h, x:x+w]
            
            if face_region.size == 0:
                return {'error': 'Invalid face region'}
            
            gray_face = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
            
            # Simple eye detection
            eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')
            eyes = eye_cascade.detectMultiScale(gray_face)
            
            return {
                'face_region_size': face_region.shape,
                'eyes_detected': len(eyes),
                'brightness': float(np.mean(gray_face)),
                'contrast': float(np.std(gray_face))
            }
        except Exception as e:
            logger.error(f"Error detecting features: {e}")
            return {'error': str(e)}
    
    def preprocess_face(self, image: np.ndarray, face_rect: Tuple[int, int, int, int]) -> Optional[Dict[str, Any]]:
        """Preprocess face region"""
        try:
            x, y, w, h = face_rect
            face = image[y:y+h, x:x+w]
            
            # Resize to standard size
            face_resized = cv2.resize(face, (224, 224))
            
            # Normalize
            face_normalized = face_resized.astype(np.float32) / 255.0
            
            return {
                'face_resized': face_resized,
                'face_normalized': face_normalized,
                'original_size': face.shape,
                'preprocessed': True
            }
        except Exception as e:
            logger.error(f"Error preprocessing face: {e}")
            return None
    
    def process_image(self, image_data, return_annotated=True) -> Dict[str, Any]:
        """Process image for facial detection"""
        try:
            # Decode image
            image, decode_info = self._decode_image(image_data)
            
            if image is None:
                return {
                    'status': 'error',
                    'message': 'Failed to decode image',
                    'debug': decode_info,
                    'faces': []
                }
            
            # Enhance image
            enhanced_image, enhancement_info = self._analyze_and_enhance_image(image)
            
            # Detect faces
            faces = self.detect_faces(image)
            
            # If no faces, try enhanced
            enhancement_applied = (
                enhancement_info.get('enhancements_applied') and 
                len(enhancement_info.get('enhancements_applied', [])) > 0
            )
            
            if not faces and enhancement_applied:
                logger.info("Retrying with enhanced image...")
                faces = self.detect_faces(enhanced_image)
            
            if not faces:
                return {
                    'status': 'error',
                    'message': 'No faces detected in image',
                    'debug': {
                        'image_size': image.shape,
                        'faces_found': 0,
                        'enhancement_applied': enhancement_info
                    },
                    'faces': []
                }
            
            result = {
                'status': 'ok',
                'message': f'Detected {len(faces)} face(s)',
                'faces': [],
                'debug': {
                    'image_size': image.shape,
                    'faces_found': len(faces),
                    'enhancement_applied': enhancement_info
                }
            }
            
            best_alignment_score = -1
            best_face_index = -1
            
            for idx, face_data_raw in enumerate(faces):
                # Extract face data
                if isinstance(face_data_raw, (tuple, list)) and len(face_data_raw) >= 5:
                    x, y, w, h, landmarks_dict = face_data_raw[0], face_data_raw[1], face_data_raw[2], face_data_raw[3], face_data_raw[4]
                    face_rect = (x, y, w, h)
                else:
                    face_rect = face_data_raw[:4]
                    landmarks_dict = {}
                
                face_data = {
                    'index': idx,
                    'coordinates': [int(face_rect[0]), int(face_rect[1]), int(face_rect[2]), int(face_rect[3])],
                    'landmarks': landmarks_dict
                }
                
                # Preprocess face
                preprocessed = self.preprocess_face(image, face_rect)
                if preprocessed:
                    face_data['preprocessing'] = {
                        'original_size': preprocessed['original_size'],
                        'normalized': True
                    }
                
                # Detect features
                features = self.detect_facial_features(image, face_rect)
                face_data['features'] = features
                
                # Calculate alignment
                x, y, w, h = face_rect
                image_area = image.shape[0] * image.shape[1]
                face_size_ratio = (w * h) / image_area if image_area > 0 else 0
                
                alignment = {
                  'face_size_ratio': face_size_ratio,
                  'score': min(int(face_size_ratio * 100), 100),
                    'is_properly_sized': self.face_size_ratio_range[0] < face_size_ratio < self.face_size_ratio_range[1]
                }
                
                face_data['alignment'] = alignment
                face_data['quality_score'] = {
                    'brightness_score': 100 if 60 <= features.get('brightness', 127) <= 220 else 50,
                    'contrast_score': 100 if features.get('contrast', 50) > 30 else 50,
                    'overall': 75
                }
                
                if alignment['score'] > best_alignment_score:
                    best_alignment_score = alignment['score']
                    best_face_index = idx
                
                result['faces'].append(face_data)
            
            result['best_face_index'] = best_face_index if best_face_index >= 0 else 0
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing image: {e}", exc_info=True)
            return {
                'status': 'error',
                'message': f'Error processing image: {str(e)}',
                'faces': [],
                'debug': {'error': str(e)}
            }


def preprocess_visitor_image(image_data, return_annotated=True):
    """Process visitor image for facial detection"""
    processor = FacialPreprocessor()
    result = processor.process_image(image_data, return_annotated=return_annotated)
    return result


def get_facial_alignment(image_data):
    """Get alignment metrics for facial recognition"""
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
        'message': result.get('message', 'No faces detected'),
        'faces_count': 0,
        'faces': []
    }


def detect_faces_in_image(image_data):
    """Detect faces in image"""
    processor = FacialPreprocessor()
    image, _ = processor._decode_image(image_data)
    if image is not None:
        return processor.detect_faces(image)
    return []
