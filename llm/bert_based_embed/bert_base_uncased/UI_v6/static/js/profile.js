let currentUser = null;
let isEditMode = false;

// Initialize page
document.addEventListener('DOMContentLoaded', function () {
  loadUserProfile();
  loadUserStats();
  loadRecentActivity();
});

// Load user profile
async function loadUserProfile() {
  try {
    const response = await fetch('/api/auth/profile', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      if (result.success) {
        currentUser = result.user;
        displayUserProfile(currentUser);
      } else {
        showToast('Không thể tải thông tin người dùng', 'error');
      }
    } else {
      window.location.href = '/login';
    }
  } catch (error) {
    console.error('Error loading profile:', error);
    showToast('Có lỗi xảy ra khi tải thông tin', 'error');
  }
}

// Display user profile
function displayUserProfile(user) {
  document.getElementById('displayName').textContent =
    user.full_name || user.username;
  document.getElementById('displayUsername').textContent =
    '@' + user.username;
  document.getElementById('displayEmail').textContent = user.email;

  // Set profile avatar
  const avatar = document.getElementById('profileAvatar');
  if (user.full_name) {
    avatar.textContent = user.full_name.charAt(0).toUpperCase();
  } else {
    avatar.textContent = user.username.charAt(0).toUpperCase();
  }

  // Fill form fields
  document.getElementById('fullName').value = user.full_name || '';
  document.getElementById('username').value = user.username || '';
  document.getElementById('email').value = user.email || '';
  document.getElementById('bio').value = user.bio || '';
}

// Load user statistics
async function loadUserStats() {
  try {
    // Load favorites count
    const favResponse = await fetch('/api/favorites', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (favResponse.ok) {
      const favResult = await favResponse.json();
      document.getElementById('favoriteCount').textContent =
        favResult.books?.length || 0;
    }

    // Load bookshelf stats
    const bookshelfResponse = await fetch('/api/bookshelf/stats', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (bookshelfResponse.ok) {
      const bookshelfResult = await bookshelfResponse.json();
      const stats = bookshelfResult.stats || {};

      document.getElementById('bookshelfCount').textContent =
        stats.total_books || 0;
      document.getElementById('totalBooks').textContent =
        stats.total_books || 0;
      document.getElementById('readBooks').textContent =
        stats.read_books || 0;
      document.getElementById('currentlyReading').textContent =
        stats.currently_reading || 0;
      document.getElementById('averageRating').textContent = (
        stats.average_rating || 0
      ).toFixed(1);
    }

    // Load chat sessions count
    const chatResponse = await fetch('/api/chat/sessions', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (chatResponse.ok) {
      const chatResult = await chatResponse.json();
      document.getElementById('chatCount').textContent =
        chatResult.sessions?.length || 0;
    }
  } catch (error) {
    console.error('Error loading stats:', error);
  }
}

// Load recent activity
async function loadRecentActivity() {
  const activityList = document.getElementById('activityList');

  // Mock recent activity for now
  setTimeout(() => {
    activityList.innerHTML = `
              <li class="activity-item">
                  <div class="activity-icon">❤️</div>
                  <div class="activity-content">
                      <div class="activity-text">Thêm "Harry Potter" vào danh sách yêu thích</div>
                      <div class="activity-time">2 giờ trước</div>
                  </div>
              </li>
              <li class="activity-item">
                  <div class="activity-icon">📚</div>
                  <div class="activity-content">
                      <div class="activity-text">Thêm "The Great Gatsby" vào tủ sách</div>
                      <div class="activity-time">1 ngày trước</div>
                  </div>
              </li>
              <li class="activity-item">
                  <div class="activity-icon">💬</div>
                  <div class="activity-content">
                      <div class="activity-text">Tạo phiên chat mới về sách khoa học</div>
                      <div class="activity-time">3 ngày trước</div>
                  </div>
              </li>
          `;
  }, 1000);
}

// Toggle edit mode
function toggleEditMode() {
  isEditMode = !isEditMode;
  const inputs = document.querySelectorAll('#profileForm .form-input');
  const editButton = document.getElementById('editButtonText');
  const editButtons = document.getElementById('editButtons');

  if (isEditMode) {
    inputs.forEach((input) => {
      if (input.id !== 'username') {
        // Username shouldn't be editable
        input.readOnly = false;
      }
    });
    editButton.textContent = 'Hủy';
    editButtons.style.display = 'block';
  } else {
    inputs.forEach((input) => (input.readOnly = true));
    editButton.textContent = 'Chỉnh sửa';
    editButtons.style.display = 'none';
    // Reset form to original values
    if (currentUser) {
      displayUserProfile(currentUser);
    }
  }
}

// Save profile
async function saveProfile() {
  try {
    const profileData = {
      full_name: document.getElementById('fullName').value,
      email: document.getElementById('email').value,
      bio: document.getElementById('bio').value,
    };

    const response = await fetch('/api/user/profile', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
      body: JSON.stringify(profileData),
    });

    if (response.ok) {
      const result = await response.json();
      if (result.success) {
        showToast('Cập nhật thông tin thành công!', 'success');
        currentUser = { ...currentUser, ...profileData };
        displayUserProfile(currentUser);
        toggleEditMode();
      } else {
        showToast(
          result.message || 'Không thể cập nhật thông tin',
          'error'
        );
      }
    } else {
      showToast('Không thể cập nhật thông tin', 'error');
    }
  } catch (error) {
    console.error('Error saving profile:', error);
    showToast('Có lỗi xảy ra khi cập nhật', 'error');
  }
}

// Cancel edit
function cancelEdit() {
  toggleEditMode();
}

// Show change password modal
function showChangePasswordModal() {
  alert(
    'Tính năng đổi mật khẩu sẽ được phát triển trong phiên bản tiếp theo!'
  );
}

// Show delete account modal
function showDeleteAccountModal() {
  if (
    confirm(
      'Bạn có chắc chắn muốn xóa tài khoản? Thao tác này không thể hoàn tác!'
    )
  ) {
    alert(
      'Tính năng xóa tài khoản sẽ được phát triển trong phiên bản tiếp theo!'
    );
  }
}

// Show toast notification
function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  document.body.appendChild(toast);

  setTimeout(() => toast.classList.add('show'), 100);
  setTimeout(() => {
    toast.classList.remove('show');
    setTimeout(() => document.body.removeChild(toast), 300);
  }, 3000);
}
