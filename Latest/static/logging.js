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
const notifyOfficeBtn = document.getElementById('notifyOfficeBtn');

let mediaStream = null;
let capturedImageData = null;
let pendingNotifications = {};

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
  } catch (err) {
    alert('Camera access denied: ' + err.message);
  }
});

captureBtn.addEventListener('click', () => {
  captureCanvas.width = cameraVideo.videoWidth;
  captureCanvas.height = cameraVideo.videoHeight;
  const ctx = captureCanvas.getContext('2d');
  ctx.drawImage(cameraVideo, 0, 0);
  capturedImageData = captureCanvas.toDataURL('image/jpeg');

  capturedImage.src = capturedImageData;
  capturedImage.style.display = 'block';
  cameraVideo.style.display = 'none';

  if (mediaStream) {
    mediaStream.getTracks().forEach(track => track.stop());
  }

  captureBtn.style.display = 'none';
  retakeBtn.style.display = 'inline-block';
});

retakeBtn.addEventListener('click', async () => {
  capturedImageData = null;
  capturedImage.style.display = 'none';
  cameraPlaceholder.querySelector('.placeholder-text').style.display = 'block';
  retakeBtn.style.display = 'none';
  startCameraBtn.style.display = 'inline-block';

  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ video: true });
    cameraVideo.srcObject = mediaStream;
    cameraVideo.style.display = 'block';
    cameraVideo.play();
    captureBtn.style.display = 'inline-block';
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

  if (!name || !address || !purpose || !time) {
    showMessage('Please fill in all fields', 'error');
    return;
  }

  // require Terms & Conditions acceptance
  const termsChecked = termsCheckboxEl() ? termsCheckboxEl().checked : false;
  if (!termsChecked) {
    showMessage('Please accept the Terms & Conditions to continue', 'error');
    return;
  }

  try {
    const response = await fetch('/log-visitor', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        address,
        purpose,
        check_in_time: time,
        photo_data: capturedImageData || null
      })
    });

    const result = await response.json();

    if (result.status === 'ok') {
      showMessage('✓ Visitor logged successfully!', 'success');
      logForm.reset();
      capturedImageData = null;
      capturedImage.style.display = 'none';
      cameraPlaceholder.querySelector('.placeholder-text').style.display = 'block';
      startCameraBtn.style.display = 'inline-block';
      retakeBtn.style.display = 'none';
      captureBtn.style.display = 'none';
    } else {
      showMessage('✗ Error: ' + result.message, 'error');
    }
  } catch (err) {
    showMessage('✗ Error: ' + err.message, 'error');
  }
});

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

// Notify Office button handler
notifyOfficeBtn.addEventListener('click', async () => {
  const name = document.getElementById('name').value.trim();
  const address = document.getElementById('address').value.trim();
  const purpose = document.getElementById('purpose').value.trim();
  const time = document.getElementById('time').value;
  const office = document.getElementById('office').value;

  // Validate required fields
  if (!name || !address || !purpose || !time || !office) {
    showMessage('Please fill in all required fields before notifying the office', 'error');
    return;
  }

  // Check notification permission
  if (!('Notification' in window)) {
    showMessage('Your browser does not support notifications', 'error');
    return;
  }

  if (Notification.permission === 'denied') {
    showMessage('Notification permission was denied. Please enable notifications in your browser settings.', 'error');
    return;
  }

  if (Notification.permission !== 'granted') {
    const result = await Notification.requestPermission();
    if (result !== 'granted') {
      showMessage('Notification permission required to send office notifications', 'error');
      return;
    }
  }

  try {
    // Send notification request to backend
    const response = await fetch('/notify-office', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name,
        address,
        purpose,
        check_in_time: time,
        office,
        photo_data: capturedImageData || null
      })
    });

    const result = await response.json();

    if (result.status === 'ok') {
      const notificationId = result.notification_id;
      
      // Show desktop notification to office
      const officeNames = {
        'main': 'Main Office',
        'branch1': 'Branch Office 1',
        'branch2': 'Branch Office 2',
        'support': 'Support Department'
      };

      const notification = new Notification('Visitor Check-In Notification', {
        title: 'New Visitor Arriving',
        body: `Visitor: ${name}\nPurpose: ${purpose}\nOffice: ${officeNames[office]}`,
        icon: '/img/2.png',
        tag: `visitor-${notificationId}`,
        requireInteraction: true,
        badge: '/img/1.jpg'
      });

      // Store notification metadata for handling responses
      pendingNotifications[`visitor-${notificationId}`] = {
        notificationId,
        name,
        address,
        purpose,
        check_in_time: time,
        office
      };

      // Handle notification click - show accept/decline options
      notification.addEventListener('click', () => {
        showNotificationResponse(notificationId, name, office, purpose);
      });

      // Also automatically show response dialog
      showNotificationResponse(notificationId, name, office, purpose);

      showMessage(`✓ Office ${officeNames[office]} has been notified!`, 'success');
    } else {
      showMessage('Error: ' + result.message, 'error');
    }
  } catch (err) {
    showMessage('Error notifying office: ' + err.message, 'error');
  }
});

// Show notification response dialog
function showNotificationResponse(notificationId, visitorName, office, purpose) {
  // Close existing modal if any
  const existingModal = document.getElementById('notificationResponseModal');
  if (existingModal) existingModal.remove();

  // Create modal for response
  const modal = document.createElement('div');
  modal.id = 'notificationResponseModal';
  modal.className = 'modal';
  modal.innerHTML = `
    <div class="modal-content notification-response">
      <div class="modal-header">
        <h3>Office Notification Response</h3>
      </div>
      <div class="modal-body">
        <p><strong>Visitor:</strong> ${escapeHtml(visitorName)}</p>
        <p><strong>Purpose:</strong> ${escapeHtml(purpose)}</p>
        <p style="margin-top: 20px; font-size: 1.1rem; font-weight: 600;"> Is this Visitor expected?</p>
      </div>
      <div class="modal-footer">
        <button id="acceptNotifBtn" class="btn-primary">✓ Accept</button>
        <button id="declineNotifBtn" class="btn-secondary">✗ Decline</button>
      </div>
    </div>
  `;
  document.body.appendChild(modal);
  modal.style.display = 'flex';

  // Handle accept
  document.getElementById('acceptNotifBtn').addEventListener('click', async () => {
    await sendNotificationResponse(notificationId, 'accepted');
    modal.remove();
    showMessage('✓ Visitor acceptance confirmed!.', 'success');
  });

  // Handle decline
  document.getElementById('declineNotifBtn').addEventListener('click', async () => {
    await sendNotificationResponse(notificationId, 'declined');
    modal.remove();
    showMessage('✗ Visitor declined.', 'error');
  });

  // Close on outside click
  modal.addEventListener('click', (e) => {
    if (e.target === modal) {
      modal.remove();
    }
  });

  // Close on ESC
  const escHandler = (e) => {
    if (e.key === 'Escape') {
      modal.remove();
      document.removeEventListener('keydown', escHandler);
    }
  };
  document.addEventListener('keydown', escHandler);
}

// Send notification response to backend
async function sendNotificationResponse(notificationId, response) {
  try {
    const res = await fetch('/notification-response', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        notification_id: notificationId,
        response: response
      })
    });

    const result = await res.json();
    if (result.status === 'ok') {
      // Show desktop notification about the response
      if (Notification.permission === 'granted') {
        const responseTitle = response === 'accepted' ? '✓ Approved' : '✗ Declined';
        const responseBody = response === 'accepted' 
          ? 'Visitor has been approved to visit the office'
          : 'Visitor request has been declined';
        
        new Notification('Visitor Response', {
          title: responseTitle,
          body: responseBody,
          icon: '/img/2.png',
          tag: `response-${notificationId}`
        });
      }
    }
  } catch (err) {
    console.error('Error sending notification response:', err);
  }
}

// Helper function to escape HTML
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}
