document
  .getElementById('loginForm')
  .addEventListener('submit', async function (e) {
    e.preventDefault();

    const username = document.getElementById('username').value.trim();
    const password = document.getElementById('password').value;

    if (!username || !password) {
      showMessage('Vui lòng nhập đầy đủ thông tin', 'error');
      return;
    }

    setLoading(true);
    clearMessages();

    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: username,
          password: password,
        }),
      });

      const result = await response.json();

      if (result.success) {
        const userRole = result.user?.role || 'user';
        const roleBadge =
          userRole === 'admin'
            ? '<span class="role-badge role-admin">ADMIN</span>'
            : '<span class="role-badge role-user">USER</span>';

        showMessage(
          `Đăng nhập thành công! ${roleBadge} Đang chuyển hướng...`,
          'success'
        );

        // Store token if provided
        if (result.token) {
          localStorage.setItem('auth_token', result.token);
        }

        // Redirect based on user role
        setTimeout(() => {
          if (userRole === 'admin') {
            window.location.href = '/admin';
          } else {
            window.location.href = '/';
          }
        }, 1500);
      } else {
        showMessage(result.message || 'Đăng nhập thất bại', 'error');
      }
    } catch (error) {
      console.error('Login error:', error);
      showMessage('Có lỗi xảy ra. Vui lòng thử lại sau.', 'error');
    } finally {
      setLoading(false);
    }
  });

// Password toggle
function togglePassword() {
  const passwordInput = document.getElementById('password');
  const toggleBtn = document.querySelector('.password-toggle-btn');

  if (passwordInput.type === 'password') {
    passwordInput.type = 'text';
    toggleBtn.textContent = '🙈';
  } else {
    passwordInput.type = 'password';
    toggleBtn.textContent = '👁️';
  }
}

// Show message
function showMessage(message, type) {
  const container = document.getElementById('messageContainer');
  const messageClass =
    type === 'error' ? 'error-message' : 'success-message';

  container.innerHTML = `
          <div class="${messageClass}">
              ${message}
          </div>
      `;
}

// Clear messages
function clearMessages() {
  document.getElementById('messageContainer').innerHTML = '';
}

// Set loading state
function setLoading(isLoading) {
  const loading = document.getElementById('loading');
  const button = document.getElementById('loginButton');

  if (isLoading) {
    loading.classList.add('show');
    button.disabled = true;
  } else {
    loading.classList.remove('show');
    button.disabled = false;
  }
}

// Handle Enter key
document.addEventListener('keypress', function (e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    document
      .getElementById('loginForm')
      .dispatchEvent(new Event('submit'));
  }
});

// Check if already logged in
window.addEventListener('load', function () {
  const token = localStorage.getItem('auth_token');
  if (token) {
    // Verify token is still valid
    fetch('/api/auth/profile', {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    })
      .then((response) => response.json())
      .then((data) => {
        if (data.success) {
          // Redirect based on user role
          if (data.user.role === 'admin') {
            window.location.href = '/admin';
          } else {
            window.location.href = '/';
          }
        }
      })
      .catch(() => {
        // Token invalid, remove it
        localStorage.removeItem('auth_token');
      });
  }
});
