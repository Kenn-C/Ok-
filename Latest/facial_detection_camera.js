/**
 * Facial Detection Integration Module
 * Handles camera preprocessing with facial region detection and alignment analysis
 * Provides real-time feedback for facial recognition vectorization
 */

class CameraFacialDetector {
    constructor(options = {}) {
        this.options = {
            minFaceSize: options.minFaceSize || 100,
            qualityThreshold: options.qualityThreshold || 0.6,
            enableAnnotation: options.enableAnnotation || true,
            detectionInterval: options.detectionInterval || 2000, // ms between detections
            alignmentCheckInterval: options.alignmentCheckInterval || 500, // ms for alignment checks
            ...options
        };
        
        this.lastDetection = null;
        this.lastAlignmentCheck = null;
        this.currentAlignmentStatus = null;
        this.detectionInProgress = false;
        this.alignmentCheckInProgress = false;
        this.alignmentCallbacks = [];
        this.canvas = document.createElement('canvas');
        this.ctx = this.canvas.getContext('2d');
    }

    /**
     * Send image to backend for facial detection
     */
    async detectFacesInImage(imageData) {
        if (this.detectionInProgress) {
            return null;
        }

        this.detectionInProgress = true;
        try {
            const response = await fetch('/api/detect-faces', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    photo_data: imageData,
                    return_annotated: this.options.enableAnnotation
                })
            });

            const result = await response.json();
            this.lastDetection = result;
            return result;

        } catch (error) {
            console.error('Facial detection error:', error);
            return {
                status: 'error',
                message: error.message,
                faces: []
            };
        } finally {
            this.detectionInProgress = false;
        }
    }

    /**
     * Preprocess image for visitor logging
     */
    async preprocessVisitorImage(imageData) {
        try {
            const response = await fetch('/api/preprocess-visitor-image', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    photo_data: imageData
                })
            });

            const result = await response.json();
            return result;

        } catch (error) {
            console.error('Image preprocessing error:', error);
            return {
                status: 'error',
                message: error.message,
                faces_detected: 0
            };
        }
    }

    /**
     * Check facial alignment for recognition vectorization
     * Real-time feedback on face position, size, and pose
     */
    async checkFacialAlignment(imageData) {
        if (this.alignmentCheckInProgress) return null;
        
        const now = Date.now();
        if (this.lastAlignmentCheck && (now - this.lastAlignmentCheck) < this.options.alignmentCheckInterval) {
            return this.currentAlignmentStatus;
        }
        
        this.alignmentCheckInProgress = true;
        this.lastAlignmentCheck = now;
        
        try {
            const response = await fetch('/api/facial-alignment', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    photo_data: imageData
                })
            });

            const result = await response.json();
            this.currentAlignmentStatus = result;
            
            // Trigger alignment callbacks
            this.alignmentCallbacks.forEach(callback => callback(result));
            
            return result;

        } catch (error) {
            console.error('Alignment check error:', error);
            return {
                status: 'error',
                message: error.message,
                ready_for_capture: false,
                faces: []
            };
        } finally {
            this.alignmentCheckInProgress = false;
        }
    }

    /**
     * Register callback for alignment status updates
     */
    onAlignmentStatusChange(callback) {
        this.alignmentCallbacks.push(callback);
    }

    /**
     * Check if detected faces meet quality requirements
     */
    validateDetectionQuality(detectionResult) {
        if (!detectionResult || detectionResult.status !== 'ok') {
            return {
                valid: false,
                reason: 'No faces detected'
            };
        }

        const faces = detectionResult.faces || [];
        if (faces.length === 0) {
            return {
                valid: false,
                reason: 'No faces detected in image'
            };
        }

        const bestFace = faces[0];
        const quality = bestFace.quality_score || {};
        const overallScore = quality.overall_score || 0;

        if (overallScore < this.options.qualityThreshold) {
            return {
                valid: false,
                reason: `Image quality too low (${(overallScore * 100).toFixed(1)}%)`,
                score: overallScore
            };
        }

        // Check for facial features
        const features = bestFace.features || {};
        const hasEyes = (features.eyes || []).length > 0;
        
        if (!hasEyes) {
            return {
                valid: false,
                reason: 'Face detection incomplete - eyes not detected',
                score: overallScore
            };
        }

        return {
            valid: true,
            score: overallScore,
            faces_detected: faces.length,
            best_face: bestFace
        };
    }

    /**
     * Draw facial regions and alignment guides on canvas
     */
    drawFacialRegions(canvas, detectionResult, alignmentStatus = null) {
        try {
            const ctx = canvas.getContext('2d');
            const width = canvas.width;
            const height = canvas.height;
            
            if (!detectionResult || !detectionResult.faces || detectionResult.faces.length === 0) {
                return;
            }

            const faces = detectionResult.faces;

            // Draw alignment guides (center crosshairs, safe zone)
            ctx.strokeStyle = 'rgba(100, 200, 255, 0.3)';
            ctx.lineWidth = 2;
            
            // Center crosshairs
            ctx.beginPath();
            ctx.moveTo(width / 2 - 30, height / 2);
            ctx.lineTo(width / 2 + 30, height / 2);
            ctx.moveTo(width / 2, height / 2 - 30);
            ctx.lineTo(width / 2, height / 2 + 30);
            ctx.stroke();

            // Safe zone rectangle (center 60% of image)
            const safeZoneWidth = width * 0.6;
            const safeZoneHeight = height * 0.6;
            const safeZoneX = (width - safeZoneWidth) / 2;
            const safeZoneY = (height - safeZoneHeight) / 2;
            
            ctx.strokeStyle = 'rgba(100, 200, 255, 0.2)';
            ctx.lineWidth = 2;
            ctx.setLineDash([5, 5]);
            ctx.strokeRect(safeZoneX, safeZoneY, safeZoneWidth, safeZoneHeight);
            ctx.setLineDash([]);

            // Draw face rectangles and alignment info
            faces.forEach((face, idx) => {
                const coords = face.coordinates;
                if (!coords || coords.length < 4) return;

                const [x, y, w, h] = coords;
                const alignment = alignmentStatus && alignmentStatus.faces && alignmentStatus.faces[idx] 
                    ? alignmentStatus.faces[idx] 
                    : null;

                // Color based on alignment score
                let color = 'rgba(0, 0, 255, 0.8)';  // Blue - detecting
                if (alignment) {
                    if (alignment.ready_for_capture) {
                        color = 'rgba(0, 255, 0, 0.8)';  // Green - ready
                    } else if (alignment.alignment_score > 0.5) {
                        color = 'rgba(255, 165, 0, 0.8)';  // Orange - acceptable
                    } else {
                        color = 'rgba(255, 0, 0, 0.8)';  // Red - needs adjustment
                    }
                }

                // Draw face rectangle
                ctx.strokeStyle = color;
                ctx.lineWidth = 3;
                ctx.strokeRect(x, y, w, h);

                // Draw status text
                if (alignment) {
                    const scoreText = `Alignment: ${(alignment.alignment_score * 100).toFixed(0)}%`;
                    const statusText = alignment.ready_for_capture ? 'READY FOR CAPTURE' : 'ADJUST POSITION';
                    
                    ctx.fillStyle = color;
                    ctx.font = 'bold 14px Arial';
                    ctx.fillText(scoreText, x, y - 20);
                    ctx.font = 'bold 12px Arial';
                    ctx.fillText(statusText, x, y - 5);
                }

                // Draw feature markers
                const features = face.features || {};
                
                // Eyes
                if (features.eyes) {
                    ctx.fillStyle = 'rgba(0, 255, 0, 0.6)';
                    features.eyes.forEach(eye => {
                        ctx.fillRect(eye[0], eye[1], eye[2], eye[3]);
                    });
                }

                // Smile region
                if (features.mouth_region) {
                    const [mx, my, mw, mh] = features.mouth_region;
                    ctx.strokeStyle = 'rgba(0, 165, 255, 0.4)';
                    ctx.lineWidth = 1;
                    ctx.strokeRect(mx, my, mw, mh);
                }
            });

        } catch (error) {
            console.error('Error drawing facial regions:', error);
        }
    }

    /**
     * Draw facial regions on canvas (legacy method)
     */
    drawFacialRegionsLegacy(canvas, detectionResult) {
        if (!detectionResult || !detectionResult.annotated_image) {
            return;
        }

        const img = new Image();
        img.onload = () => {
            canvas.width = img.width;
            canvas.height = img.height;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(img, 0, 0);
        };
        img.src = detectionResult.annotated_image;
    }

    /**
     * Get detection feedback message for UI
     */
    getDetectionFeedback(detectionResult) {
        const validation = this.validateDetectionQuality(detectionResult);
        
        let feedback = {
            icon: '❌',
            message: validation.reason,
            color: '#ef4444',
            valid: validation.valid
        };

        if (validation.valid) {
            const score = validation.score || 0;
            const quality = score > 0.8 ? 'Excellent' : score > 0.6 ? 'Good' : 'Fair';
            
            feedback = {
                icon: '✅',
                message: `${quality} quality face detected (${(score * 100).toFixed(0)}%)`,
                color: '#10b981',
                valid: true
            };
        }

        return feedback;
    }
}

/**
 * Integration with logging.js camera module
 */
function setupFacialDetectionForCamera() {
    const detector = new CameraFacialDetector({
        minFaceSize: 100,
        qualityThreshold: 0.6,
        enableAnnotation: true,
        detectionInterval: 2000
    });

    // Hook into existing capture functionality
    const originalCaptureBtn = document.getElementById('captureBtn');
    if (originalCaptureBtn) {
        originalCaptureBtn.addEventListener('click', async (e) => {
            // Get the captured image
            const canvas = document.getElementById('captureCanvas');
            const imageData = canvas.toDataURL('image/jpeg', 0.9);

            // Show detection status
            const statusEl = document.getElementById('faceDetectionStatus');
            if (statusEl) {
                statusEl.innerHTML = '🔍 Detecting facial features...';
                statusEl.style.display = 'block';
            }

            // Run facial detection
            const detection = await detector.preprocessVisitorImage(imageData);
            const validation = detector.validateDetectionQuality(detection);
            const feedback = detector.getDetectionFeedback(detection);

            // Update status UI
            if (statusEl) {
                statusEl.innerHTML = `${feedback.icon} ${feedback.message}`;
                statusEl.style.color = feedback.color;
            }

            // Store detection result for form submission
            window.faceDetectionResult = {
                detection: detection,
                validation: validation,
                timestamp: new Date().toISOString()
            };

            if (!validation.valid) {
                console.warn('Face detection failed validation:', validation.reason);
                // Don't prevent capture, but warn user
                if (statusEl) {
                    statusEl.style.color = '#f59e0b';
                }
            }
        });
    }

    return detector;
}

/**
 * Display facial detection status in UI
 */
function createFaceDetectionStatusElement() {
    const statusEl = document.createElement('div');
    statusEl.id = 'faceDetectionStatus';
    statusEl.style.cssText = `
        margin-top: 12px;
        padding: 12px;
        border-radius: 8px;
        background: #f0f9ff;
        border: 2px solid #3b82f6;
        color: #1e40af;
        font-weight: 500;
        text-align: center;
        display: none;
        font-size: 0.95rem;
        animation: slideIn 0.3s ease-out;
    `;
    
    const cameraCard = document.querySelector('.camera-card');
    if (cameraCard) {
        cameraCard.appendChild(statusEl);
    }
    
    return statusEl;
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    // Create status element
    createFaceDetectionStatusElement();
    
    // Setup detector
    const detector = setupFacialDetectionForCamera();
    
    // Make detector available globally for other scripts
    window.cameraFacialDetector = detector;
    
    console.log('✓ Facial detection initialized for camera module');
});
