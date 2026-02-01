// Admin dashboard
const filterStartEl = document.getElementById('filterStart');
const filterEndEl = document.getElementById('filterEnd');
const filterNameEl = document.getElementById('filterName');
const applyFiltersBtn = document.getElementById('applyFilters');
const resetFiltersBtn = document.getElementById('resetFilters');
const exportBtn = document.getElementById('exportBtn');
const logsTableBody = document.getElementById('logsTableBody');
const logCountEl = document.getElementById('logCount');
const imageModal = document.getElementById('imageModal');
const modalImage = document.getElementById('modalImage');
const closeModal = document.querySelector('.close');
const userFilterEl = document.getElementById('userFilter');
const exportUsersBtn = document.getElementById('exportUsersBtn');
const usersTableBody = document.getElementById('usersTableBody');
const userCountEl = document.getElementById('userCount');

let allLogs = [];
let allUsers = [];

// Check authentication on page load
checkAuth();

// Tab switching
function switchTab(tab) {
  const visitorsTab = document.getElementById('visitorsTab');
  const usersTab = document.getElementById('usersTab');
  const visitorsCard = document.getElementById('visitorsLogsCard');
  const usersCard = document.getElementById('usersLogsCard');
  const visitorBtn = document.getElementById('visitorTabBtn');
  const usersBtn = document.getElementById('usersTabBtn');

  if (tab === 'visitors') {
    visitorsTab.style.display = 'block';
    usersTab.style.display = 'none';
    visitorsCard.style.display = 'block';
    usersCard.style.display = 'none';
    visitorBtn.classList.add('active');
    visitorBtn.classList.remove('btn-secondary');
    visitorBtn.classList.add('btn-primary');
    usersBtn.classList.remove('active');
    usersBtn.classList.add('btn-secondary');
    usersBtn.classList.remove('btn-primary');
    loadLogs();
  } else {
    visitorsTab.style.display = 'none';
    usersTab.style.display = 'block';
    visitorsCard.style.display = 'none';
    usersCard.style.display = 'block';
    visitorBtn.classList.remove('active');
    visitorBtn.classList.add('btn-secondary');
    visitorBtn.classList.remove('btn-primary');
    usersBtn.classList.add('active');
    usersBtn.classList.remove('btn-secondary');
    usersBtn.classList.add('btn-primary');
    loadUsers();
  }
}

async function checkAuth() {
  try {
    const res = await fetch('/admin/verify');
    const data = await res.json();
    if (!data.authenticated) {
      window.location.href = '/admin-login';
      return;
    }
    // Authenticated, load logs
    loadLogs();
  } catch (err) {
    console.error('Auth check failed:', err);
    window.location.href = '/admin-login';
  }
}

function loadLogs(startDate = null, endDate = null, nameFilter = null) {
  let url = '/admin/logs';
  const params = [];

  if (startDate) params.push('start_date=' + encodeURIComponent(startDate));
  if (endDate) params.push('end_date=' + encodeURIComponent(endDate));
  if (nameFilter) params.push('name=' + encodeURIComponent(nameFilter));

  if (params.length) url += '?' + params.join('&');

  fetch(url)
    .then(res => res.json())
    .then(data => {
      if (data.status === 'ok') {
        allLogs = data.logs;
        renderTable(allLogs);
        logCountEl.textContent = allLogs.length;
      } else {
        alert('Error: ' + data.message);
      }
    })
    .catch(err => alert('Error loading logs: ' + err.message));
}

function renderTable(logs) {
  logsTableBody.innerHTML = '';

  if (logs.length === 0) {
    logsTableBody.innerHTML = '<tr><td colspan="10" class="empty-state">No visitor logs found</td></tr>';
    return;
  }

  logs.forEach(log => {
    const row = document.createElement('tr');
    const responseStatus = log.response ? 
      (log.response === 'accepted' ? 
        '<span class="status-badge status-accepted">✓ Accepted</span>' : 
        '<span class="status-badge status-declined">✗ Declined</span>') : 
      '<span class="status-badge status-pending">⊙ Pending</span>';
    
    row.innerHTML = `
      <td>${log.id}</td>
      <td>${escapeHtml(log.name)}</td>
      <td>${escapeHtml(log.address)}</td>
      <td>${escapeHtml(log.purpose)}</td>
      <td>${new Date(log.check_in_time).toLocaleString()}</td>
      <td>${escapeHtml(log.target_person_name || '—')}</td>
      <td>${responseStatus}</td>
      <td>${escapeHtml(log.approval_by_name || '—')}</td>
      <td>
        ${log.photo_data ? `<img src="${log.photo_data}" alt="Photo" class="photo-thumbnail" onclick="showImageModal('${log.photo_data.replace(/'/g, "\\'")}')">` : '—'}
      </td>
      <td>
        <button class="action-btn" onclick="deleteLog(${log.id})">Delete</button>
      </td>
    `;
    logsTableBody.appendChild(row);
  });
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function showImageModal(imageSrc) {
  modalImage.src = imageSrc;
  imageModal.style.display = 'flex';
}

closeModal.addEventListener('click', () => {
  imageModal.style.display = 'none';
});

imageModal.addEventListener('click', (e) => {
  if (e.target === imageModal) {
    imageModal.style.display = 'none';
  }
});

function deleteLog(logId) {
  if (!confirm('Are you sure you want to delete this log?')) return;

  fetch(`/admin/logs/delete/${logId}`, { method: 'DELETE' })
    .then(res => res.json())
    .then(data => {
      if (data.status === 'ok') {
        loadLogs(filterStartEl.value, filterEndEl.value, filterNameEl.value);
      } else {
        alert('Error: ' + data.message);
      }
    })
    .catch(err => alert('Error: ' + err.message));
}

applyFiltersBtn.addEventListener('click', () => {
  const startDate = filterStartEl.value ? new Date(filterStartEl.value).toISOString() : null;
  const endDate = filterEndEl.value ? new Date(filterEndEl.value).toISOString() : null;
  const nameFilter = filterNameEl.value.trim();

  loadLogs(startDate, endDate, nameFilter);
});

resetFiltersBtn.addEventListener('click', () => {
  filterStartEl.value = '';
  filterEndEl.value = '';
  filterNameEl.value = '';
  loadLogs();
});

exportBtn.addEventListener('click', () => {
  if (allLogs.length === 0) {
    alert('No logs to export');
    return;
  }

  let csv = 'ID,Name,Address,Purpose,Check-In Time,Created At\n';
  allLogs.forEach(log => {
    csv += `${log.id},"${log.name.replace(/"/g, '""')}","${log.address.replace(/"/g, '""')}","${log.purpose.replace(/"/g, '""')}","${log.check_in_time}","${log.created_at}"\n`;
  });

  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement('a');
  const url = URL.createObjectURL(blob);
  link.setAttribute('href', url);
  link.setAttribute('download', `visitor-logs-${new Date().toISOString().slice(0, 10)}.csv`);
  link.style.visibility = 'hidden';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
});

// Load users from mobile app
function loadUsers(roleFilter = null) {
  let url = '/api/users/list';
  if (roleFilter && roleFilter !== 'all') {
    url += '?role=' + encodeURIComponent(roleFilter);
  }

  fetch(url)
    .then(res => res.json())
    .then(data => {
      if (data.status === 'ok') {
        allUsers = data.users || [];
        renderUsers(allUsers);
        userCountEl.textContent = allUsers.length;
      } else {
        alert('Error: ' + data.message);
        allUsers = [];
        renderUsers([]);
      }
    })
    .catch(err => {
      console.error('Error loading users:', err);
      alert('Error loading users: ' + err.message);
      allUsers = [];
      renderUsers([]);
    });
}

function renderUsers(users) {
  usersTableBody.innerHTML = '';

  if (users.length === 0) {
    usersTableBody.innerHTML = '<tr><td colspan="9" class="empty-state">No registered mobile app users found</td></tr>';
    return;
  }

  users.forEach(user => {
    const row = document.createElement('tr');
    const regDate = user.registration_date ? new Date(user.registration_date).toLocaleDateString() : '—';
    const notificationCount = user.notification_count || 0;
    
    row.innerHTML = `
      <td>${user.id}</td>
      <td>${escapeHtml(user.name)}</td>
      <td>${escapeHtml(user.email)}</td>
      <td>${escapeHtml(user.phone || '—')}</td>
      <td>${escapeHtml(user.role || '—')}</td>
      <td>${escapeHtml(user.department || '—')}</td>
      <td>${escapeHtml(user.year_level || '—')}</td>
      <td>${regDate}</td>
      <td>${notificationCount}</td>
    `;
    usersTableBody.appendChild(row);
  });
}

// User filter change event
if (userFilterEl) {
  userFilterEl.addEventListener('change', () => {
    loadUsers(userFilterEl.value);
  });
}

// Export users to CSV
if (exportUsersBtn) {
  exportUsersBtn.addEventListener('click', () => {
    if (allUsers.length === 0) {
      alert('No users to export');
      return;
    }

    let csv = 'ID,Name,Email,Phone,Role,Department,Year Level,Registration Date,Notifications Received\n';
    allUsers.forEach(user => {
      const regDate = user.registration_date ? new Date(user.registration_date).toLocaleDateString() : '';
      csv += `${user.id},"${user.name.replace(/"/g, '""')}","${user.email.replace(/"/g, '""')}","${(user.phone || '').replace(/"/g, '""')}","${(user.role || '').replace(/"/g, '""')}","${(user.department || '').replace(/"/g, '""')}","${(user.year_level || '').replace(/"/g, '""')}","${regDate}",${user.notification_count || 0}\n`;
    });

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    link.setAttribute('href', url);
    link.setAttribute('download', `mobile-users-${new Date().toISOString().slice(0, 10)}.csv`);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  });
}

// Logout button
document.getElementById('logoutBtn').addEventListener('click', async () => {
  if (!confirm('Are you sure you want to logout?')) return;
  
  try {
    await fetch('/admin/logout', { method: 'POST' });
    window.location.href = '/';
  } catch (err) {
    alert('Error logging out: ' + err.message);
  }
});
