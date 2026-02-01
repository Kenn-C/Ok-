const loginForm = document.getElementById('loginForm');
const errorMsg = document.getElementById('errorMsg');

loginForm.addEventListener('submit', async (e) => {
  e.preventDefault();

  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;

  if (!username || !password) {
    showError('Please enter both username and password');
    return;
  }

  try {
    const response = await fetch('/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });

    const result = await response.json();

    if (result.status === 'ok') {
      // Login successful, redirect to admin dashboard
      window.location.href = '/admin';
    } else {
      showError(result.message || 'Login failed');
    }
  } catch (err) {
    showError('Error: ' + err.message);
  }
});

function showError(text) {
  errorMsg.textContent = text;
  errorMsg.style.display = 'block';
}
