// Camera handling
const startCameraBtn = document.getElementById('startCameraBtn');
const captureBtn = document.getElementById('captureBtn');
const retakeBtn = document.getElementById('retakeBtn');
const cameraVideo = document.getElementById('cameraVideo');
const captureCanvas = document.getElementById('captureCanvas');
const capturedImage = document.getElementById('capturedImage');
const cameraPlaceholder = document.getElementById('cameraPlaceholder');
const logForm = document.getElementById('logForm');
const submitMessage = document.getElementById('submitMessage');

let mediaStream = null;
let capturedImageData = null;

// Registered individual search variables
let selectedStudentId = null;
let selectedStudentName = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    const studentSearch = document.getElementById('studentSearch');
    if (studentSearch) {
        studentSearch.addEventListener('input', debounce(searchStudents, 300));
    }
});

function searchStudents(event) {
    // Search for registered students/users with error handling
    const query = event.target.value.trim();
    const resultsDiv = document.getElementById('studentSearchResults');
    
    if (query.length < 2) {
        resultsDiv.innerHTML = '';
        resultsDiv.classList.remove('active');
        return;
    }
    
    // Show loading state
    resultsDiv.innerHTML = '<p style="color:#6b7280; padding: 10px;">Searching...</p>';
    resultsDiv.classList.add('active');
    
    fetch(`/api/users/search?q=${encodeURIComponent(query)}`)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            if (data.status === 'ok' && Array.isArray(data.users)) {
                displaySearchResults(data.users);
            } else {
                console.warn('Search returned no results:', data);
                resultsDiv.innerHTML = '<p style="color:#6b7280; padding: 10px;">No results found</p>';
                resultsDiv.classList.add('active');
            }
        })
        .catch(error => {
            console.error('User search failed:', error);
            resultsDiv.innerHTML = '<p style="color:#ef4444; padding: 10px;">Search failed. Please try again.</p>';
            resultsDiv.classList.add('active');
        });
}

function displaySearchResults(users) {
    const resultsDiv = document.getElementById('studentSearchResults');
    
    if (!Array.isArray(users) || users.length === 0) {
        resultsDiv.innerHTML = '<p style="color:#6b7280; padding: 10px;">No results found</p>';
        resultsDiv.classList.add('active');
        return;
    }
    
    let html = '<div class="search-results-list">';
    users.forEach(user => {
        html += `
            <div class="search-result-item" onclick="selectStudent(${user.id}, '${user.name.replace(/'/g, "\\'")}')">
                <strong>${user.name}</strong><br>
                <small>${user.role.toUpperCase()} - ${user.department}${user.year_level ? ' (' + user.year_level + ')' : ''}</small>
            </div>
        `;
    });
    html += '</div>';
    
    resultsDiv.innerHTML = html;
    resultsDiv.classList.add('active');
}

function selectStudent(id, name) {
    selectedStudentId = id;
    selectedStudentName = name;
    document.getElementById('selectedStudentId').value = id;
    document.getElementById('selectedStudentName').value = name;
    document.getElementById('studentSearch').value = name;
    const resultsDiv = document.getElementById('studentSearchResults');
    resultsDiv.innerHTML = '';
    resultsDiv.classList.remove('active');
    document.getElementById('selectedStudentDisplay').textContent = '✓ Selected: ' + name;
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Terms modal / checkbox handling
const termsLinkEl = document.getElementById('termsLink');
const termsCheckboxEl = () => document.getElementById('termsCheckbox');

startCameraBtn.addEventListener('click', async () => {
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ video: true });
    cameraVideo.srcObject = mediaStream;
    cameraVideo.style.display = 'block';
    cameraVideo.play();
    cameraPlaceholder.querySelector('.placeholder-text').style.display = 'none';
    startCameraBtn.style.display = 'none';
    captureBtn.style.display = 'inline-block';
    
    // Start real-time alignment monitoring
    if (facialDetector && cameraVideo) {
        alignmentMonitoringInterval = setInterval(async () => {
            try {
                captureCanvas.width = cameraVideo.videoWidth;
                captureCanvas.height = cameraVideo.videoHeight;
                const ctx = captureCanvas.getContext('2d');
                ctx.imageSmoothingEnabled = true;
                ctx.imageSmoothingQuality = 'high';
                ctx.drawImage(cameraVideo, 0, 0);
                
                // Use high-quality JPEG for consistent face detection
                const imageData = captureCanvas.toDataURL('image/jpeg', 0.95);
                await facialDetector.checkFacialAlignment(imageData);
            } catch (error) {
                console.error('Alignment monitoring error:', error);
            }
        }, 500);
    }
  } catch (err) {
    alert('Camera access denied: ' + err.message);
  }
});

captureBtn.addEventListener('click', async () => {
  // Stop alignment monitoring
  if (alignmentMonitoringInterval) {
    clearInterval(alignmentMonitoringInterval);
    alignmentMonitoringInterval = null;
  }
  
  try {
    // Ensure canvas matches video dimensions exactly
    const videoWidth = cameraVideo.videoWidth;
    const videoHeight = cameraVideo.videoHeight;
    
    if (videoWidth === 0 || videoHeight === 0) {
      alert('Camera feed not ready. Please try again.');
      return;
    }
    
    captureCanvas.width = videoWidth;
    captureCanvas.height = videoHeight;
    const ctx = captureCanvas.getContext('2d');
    
    // Configure canvas for high-quality output
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    
    // Draw image multiple times to ensure clarity
    ctx.drawImage(cameraVideo, 0, 0, videoWidth, videoHeight);
    
    // Capture multiple times and use the clearest one (for stability)
    let bestImageData = null;
    let bestScore = -1;
    
    for (let attempt = 0; attempt < 3; attempt++) {
      // Small delay between captures to avoid identical frames
      if (attempt > 0) {
        await new Promise(r => setTimeout(r, 50));
        ctx.drawImage(cameraVideo, 0, 0, videoWidth, videoHeight);
      }
      
      const imageData = captureCanvas.toDataURL('image/jpeg', 0.95);
      
      // Validate image data
      if (imageData && imageData.length > 5000) {
        // Simple heuristic: longer compressed JPEG usually means more detail
        if (imageData.length > bestScore) {
          bestScore = imageData.length;
          bestImageData = imageData;
        }
      }
    }
    
    if (!bestImageData) {
      alert('Failed to capture high-quality image. Please try again.');
      return;
    }

    capturedImageData = bestImageData;
    capturedImage.src = capturedImageData;
    capturedImage.style.display = 'block';
    cameraVideo.style.display = 'none';
    
    // Hide alignment status on capture and show preprocessing status
    if (alignmentStatusElement) {
      alignmentStatusElement.style.display = 'none';
    }
    
    // Show preprocessing status
    const preprocessingStatusEl = document.getElementById('preprocessingStatus');
    if (preprocessingStatusEl) {
      preprocessingStatusEl.style.display = 'block';
      preprocessingStatusEl.querySelector('#preprocessScore').textContent = '...';
      preprocessingStatusEl.querySelector('#preprocessChecks').innerHTML = `
        <div class="preprocess-item">
          <span class="process-icon">⏳</span>
          <span class="process-text">Analyzing image quality and face alignment...</span>
        </div>
      `;
    }

    if (mediaStream) {
      mediaStream.getTracks().forEach(track => track.stop());
    }

    captureBtn.style.display = 'none';
    retakeBtn.style.display = 'inline-block';
    
    // Perform facial preprocessing analysis
    performPreprocessingAnalysis(bestImageData);
    
  } catch (error) {
    console.error('Capture error:', error);
    alert('Error capturing image: ' + error.message);
  }
});

// Perform image preprocessing and quality analysis
async function performPreprocessingAnalysis(imageData) {
  try {
    const preprocessingStatusEl = document.getElementById('preprocessingStatus');
    if (!preprocessingStatusEl) return;
    
    // Call preprocessing endpoint to analyze image quality
    const response = await fetch('/api/preprocess-image', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_data: imageData })
    });
    
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }
    
    const result = await response.json();
    
    if (result.status === 'ok') {
      // Update preprocessing status with results
      const checks = result.analysis || {};
      
      let checksHTML = '';
      const analysisItems = [
        { name: 'Image Quality', status: checks.quality_score > 0.6, score: checks.quality_score },
        { name: 'Face Detected', status: checks.face_detected, count: checks.face_count },
        { name: 'Good Lighting', status: checks.good_lighting, level: checks.brightness_level },
        { name: 'Proper Contrast', status: checks.good_contrast, value: checks.contrast_value }
      ];
      
      analysisItems.forEach(item => {
        const icon = item.status ? '✓' : '•';
        const color = item.status ? 'color: #059669;' : 'color: #f59e0b;';
        checksHTML += `<div class="preprocess-item" style="${color}"><span class="process-icon">${icon}</span><span class="process-text">${item.name}</span></div>`;
      });
      
      preprocessingStatusEl.querySelector('#preprocessChecks').innerHTML = checksHTML;
      
      // Update score
      const overallScore = Math.round((
        (checks.quality_score || 0) * 0.3 +
        (checks.good_lighting ? 1 : 0) * 0.35 +
        (checks.good_contrast ? 1 : 0) * 0.35
      ) * 100);
      
      preprocessingStatusEl.querySelector('#preprocessScore').textContent = overallScore + '%';
      
      // Show readiness message
      if (checks.ready_for_capture) {
        checksHTML += '<div style="margin-top: 8px; padding: 8px; background: #d1fae5; border-radius: 6px; color: #059669; font-weight: 600;">✓ Image ready for facial recognition</div>';
      }
      
    } else {
      // Show analysis failure gracefully
      preprocessingStatusEl.querySelector('#preprocessChecks').innerHTML = `
        <div class="preprocess-item" style="color: #f59e0b;">
          <span class="process-icon">⚠️</span>
          <span class="process-text">Could not analyze image quality - proceeding with submission</span>
        </div>
      `;
    }
  } catch (error) {
    console.error('Preprocessing analysis error:', error);
    // Don't fail silently - show error but allow form submission
    const preprocessingStatusEl = document.getElementById('preprocessingStatus');
    if (preprocessingStatusEl) {
      preprocessingStatusEl.querySelector('#preprocessChecks').innerHTML = `
        <div class="preprocess-item" style="color: #f59e0b;">
          <span class="process-icon">⚠️</span>
          <span class="process-text">Image quality analysis unavailable</span>
        </div>
      `;
    }
  }
}

retakeBtn.addEventListener('click', async () => {
  capturedImageData = null;
  capturedImage.style.display = 'none';
  cameraPlaceholder.querySelector('.placeholder-text').style.display = 'block';
  retakeBtn.style.display = 'none';
  startCameraBtn.style.display = 'inline-block';
  
  // Hide preprocessing status on retake
  const preprocessingStatusEl = document.getElementById('preprocessingStatus');
  if (preprocessingStatusEl) {
    preprocessingStatusEl.style.display = 'none';
  }
  
  // Show alignment status element again
  if (alignmentStatusElement) {
    alignmentStatusElement.style.display = 'block';
  }

  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ video: true });
    cameraVideo.srcObject = mediaStream;
    cameraVideo.style.display = 'block';
    cameraVideo.play();
    cameraPlaceholder.querySelector('.placeholder-text').style.display = 'none';
    startCameraBtn.style.display = 'none';
    captureBtn.style.display = 'inline-block';
    
    // Restart alignment monitoring
    if (facialDetector && cameraVideo) {
        alignmentMonitoringInterval = setInterval(async () => {
            try {
                captureCanvas.width = cameraVideo.videoWidth;
                captureCanvas.height = cameraVideo.videoHeight;
                const ctx = captureCanvas.getContext('2d');
                ctx.imageSmoothingEnabled = true;
                ctx.imageSmoothingQuality = 'high';
                ctx.drawImage(cameraVideo, 0, 0);
                
                // Use high-quality JPEG for consistent face detection
                const imageData = captureCanvas.toDataURL('image/jpeg', 0.95);
                await facialDetector.checkFacialAlignment(imageData);
            } catch (error) {
                console.error('Alignment monitoring error:', error);
            }
        }, 500);
    }
  } catch (err) {
    alert('Camera access denied: ' + err.message);
  }
});

// Terms modal behavior: fetch and show terms, lock background scroll
if (termsLinkEl) {
  termsLinkEl.addEventListener('click', async (e) => {
    e.preventDefault();
    try {
      const res = await fetch('/terms.html');
      if (!res.ok) throw new Error('Failed to load terms');
      const html = await res.text();

      let termsModal = document.getElementById('termsModal');
      if (!termsModal) {
        termsModal = document.createElement('div');
        termsModal.id = 'termsModal';
        termsModal.className = 'modal';
        termsModal.style.display = 'none';
        termsModal.innerHTML = `
          <div class="modal-content">
            <div class="modal-header">
              <h3>Terms & Conditions</h3>
            </div>
            <div class="modal-body" id="termsModalContent"></div>
          </div>`;
        document.body.appendChild(termsModal);
      }

      const contentEl = document.getElementById('termsModalContent');
      if (contentEl) contentEl.innerHTML = html;

      // show modal and lock background scroll
      termsModal.style.display = 'flex';
      document.body.style.overflow = 'hidden';

      // wire the 'I Understand' button inside terms to accept and close
      const agreeBtn = document.getElementById('termsAgreeBtn');
      if (agreeBtn) {
        agreeBtn.onclick = () => {
          const cb = termsCheckboxEl();
          if (cb) cb.checked = true;
          termsModal.style.display = 'none';
          document.body.style.overflow = '';
        };
      }

      // allow clicking outside to close
      termsModal.onclick = (ev) => { 
        if (ev.target === termsModal) { 
          termsModal.style.display = 'none'; 
          document.body.style.overflow = ''; 
        } 
      };

      // ESC key closes modal
      const escHandler = (ev) => { 
        if (ev.key === 'Escape') { 
          termsModal.style.display = 'none'; 
          document.body.style.overflow = ''; 
          document.removeEventListener('keydown', escHandler); 
        } 
      };
      document.addEventListener('keydown', escHandler);

    } catch (err) {
      alert('Could not load Terms & Conditions: ' + err.message);
    }
  });
}

// Form submission
logForm.addEventListener('submit', async (e) => {
  e.preventDefault();

  const name = document.getElementById('name').value.trim();
  const address = document.getElementById('address').value.trim();
  const purpose = document.getElementById('purpose').value.trim();
  const time = document.getElementById('time').value;

  // Validate all required fields
  if (!name || !address || !purpose || !time) {
    showMessage('Please fill in all required fields', 'error');
    return;
  }

  // Validate that a registered individual was selected
  if (!selectedStudentId || !selectedStudentName) {
    showMessage('Please select a registered individual from the search results', 'error');
    return;
  }

  // Require Terms & Conditions acceptance
  const termsChecked = termsCheckboxEl() ? termsCheckboxEl().checked : false;
  if (!termsChecked) {
    showMessage('Please accept the Terms & Conditions to continue', 'error');
    return;
  }

  try {
    // Show processing message
    showMessage('Processing visitor information and facial recognition...', 'info');
    
    const response = await fetch('/log-visitor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        address,
        purpose,
        check_in_time: time,
        photo_data: capturedImageData || null,
        target_person_id: selectedStudentId,
        target_person_name: selectedStudentName
      })
    });

    // Check if response is okay
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result = await response.json();

    if (result.status === 'ok') {
      showMessage('✓ Visitor logged successfully! Click "Notify Office" to send notification.', 'success');
      logForm.reset();
      selectedStudentId = null;
      selectedStudentName = null;
      document.getElementById('selectedStudentDisplay').innerHTML = '';
      document.getElementById('studentSearch').value = '';
      document.getElementById('studentSearchResults').innerHTML = '';
      capturedImageData = null;
      capturedImage.style.display = 'none';
      cameraPlaceholder.querySelector('.placeholder-text').style.display = 'block';
      startCameraBtn.style.display = 'inline-block';
      retakeBtn.style.display = 'none';
      captureBtn.style.display = 'none';
    } else {
      // More detailed error message for debugging
      let errorMsg = result.message || 'Unknown error occurred';
      showMessage('✗ Error: ' + errorMsg, 'error');
    }
  } catch (err) {
    console.error('Visitor logging error:', err);
    if (err instanceof TypeError) {
      showMessage('✗ Network Error: Unable to reach server. Please check your connection.', 'error');
    } else {
      showMessage('✗ Error: ' + (err.message || 'An unexpected error occurred'), 'error');
    }
  }
});

// Notify Office button handler
const notifyOfficeBtn = document.getElementById('notifyOfficeBtn');
if (notifyOfficeBtn) {
  notifyOfficeBtn.addEventListener('click', async () => {
    const visitorName = document.getElementById('name').value.trim();
    const address = document.getElementById('address').value.trim();
    const purpose = document.getElementById('purpose').value.trim();
    const time = document.getElementById('time').value;
    const searchName = document.getElementById('studentSearch').value.trim();

    // Validate form is filled
    if (!visitorName || !address || !purpose || !time) {
      showMessage('Please fill in all visitor information first', 'error');
      return;
    }

    // Always search fresh from the input field - don't rely on selectedStudentId
    if (!searchName || searchName.length < 2) {
      showMessage('Please enter a name in "Who are you visiting?" field', 'error');
      return;
    }

    // Search for the person in database
    try {
      const searchResponse = await fetch(`/api/users/search?q=${encodeURIComponent(searchName)}`);
      const searchData = await searchResponse.json();

      if (searchData.status === 'ok' && searchData.users && searchData.users.length > 0) {
        // Found matching user(s) - use the first match
        const matchedUser = searchData.users[0];
        sendNotification(visitorName, address, purpose, time, matchedUser.id, matchedUser.name);
      } else {
        showMessage('Person not found in database. Please check the name and try again.', 'error');
      }
    } catch (error) {
      showMessage('Error searching database: ' + error.message, 'error');
    }
  });
}

async function sendNotification(visitorName, address, purpose, time, personId, personName) {
  try {
    const response = await fetch('/notify-office', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: visitorName,
        address,
        purpose,
        check_in_time: time,
        photo_data: capturedImageData || null,
        target_person_id: personId,
        target_person_name: personName,
        visitor_type: 'student_visit'
      })
    });

    const result = await response.json();
    if (result.status === 'ok') {
      showMessage(`✓ ${personName} has been notified! They will see the notification on their mobile app.`, 'success');
      // Get notification ID for polling
      const notificationId = result.notification_id;
      if (notificationId) {
        // Start polling for decision
        pollForDecision(notificationId, personName);
      }
    } else {
      showMessage('✗ Error: ' + result.message, 'error');
    }
  } catch (err) {
    showMessage('✗ Error sending notification: ' + err.message, 'error');
  }
}

async function pollForDecision(notificationId, personName) {
  // Poll for up to 3 minutes for a decision
  let attempts = 0;
  const maxAttempts = 36; // 36 * 5 seconds = 3 minutes
  
  const pollInterval = setInterval(async () => {
    attempts++;
    
    if (attempts > maxAttempts) {
      clearInterval(pollInterval);
      // Timeout after 3 minutes
      return;
    }
    
    try {
      const response = await fetch(`/api/check-notification/${notificationId}`);
      const data = await response.json();
      
      if (data.status === 'ok' && data.response) {
        clearInterval(pollInterval);
        // Decision received!
        if (data.response === 'accepted') {
          showFloatingNotification(
            '✓✓',
            `Great! <strong>${personName}</strong> ACCEPTED the visitor notification.`
          );
        } else if (data.response === 'declined') {
          showFloatingNotification(
            '✗',
            `<strong>${personName}</strong> DECLINED the visitor notification.`,
            'declined'
          );
        }
        return;
      }
    } catch (err) {
      console.error('Error polling for decision:', err);
    }
  }, 5000); // Poll every 5 seconds
}

function showFloatingNotification(icon, message, status = 'accepted') {
  const notification = document.getElementById('decisionNotification');
  const iconEl = document.getElementById('notificationIcon');
  const messageEl = document.getElementById('notificationMessage');
  
  // Set icon and color based on status
  if (status === 'accepted') {
    iconEl.innerHTML = '✓✓';
    iconEl.style.color = '#10b981';
  } else if (status === 'declined') {
    iconEl.innerHTML = '✗';
    iconEl.style.color = '#dc2626';
  }
  
  messageEl.innerHTML = message;
  
  // Show notification
  notification.classList.add('show');
  notification.style.display = 'flex';
  
  // Auto-hide after 6 seconds
  setTimeout(() => {
    closeDecisionNotification();
  }, 6000);
}

function closeDecisionNotification() {
  const notification = document.getElementById('decisionNotification');
  notification.classList.remove('show');
  setTimeout(() => {
    notification.style.display = 'none';
  }, 300);
}

function showMessage(text, type) {
  submitMessage.textContent = text;
  submitMessage.className = 'message ' + type;
  submitMessage.style.display = 'block';
  setTimeout(() => {
    submitMessage.style.display = 'none';
  }, 5000);
}

// Set current datetime as default
const now = new Date();
now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
document.getElementById('time').value = now.toISOString().slice(0, 16);

// Request notification permission on page load
if ('Notification' in window && Notification.permission === 'default') {
  Notification.requestPermission();
}

// Helper function to escape HTML
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}
