// Form submission handler
document
  .getElementById('registerForm')
  .addEventListener('submit', async function (e) {
    e.preventDefault();

    clearMessages();

    const formData = new FormData(this);
    const data = {
      username: formData.get('username'),
      email: formData.get('email'),
      password: formData.get('password'),
      confirmPassword: formData.get('confirmPassword'),
    };

    // Client-side validation
    if (!validateForm(data)) {
      return;
    }

    setLoading(true);

    try {
      const response = await fetch('/api/auth/register', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: data.username,
          email: data.email,
          password: data.password,
        }),
      });

      const result = await response.json();

      if (response.ok) {
        showMessage(
          'Account created successfully! Redirecting to login...',
          'success'
        );
        setTimeout(() => {
          window.location.href = '/login';
        }, 2000);
      } else {
        showMessage(
          result.error || 'Registration failed. Please try again.',
          'error'
        );
      }
    } catch (error) {
      showMessage(
        'Network error. Please check your connection and try again.',
        'error'
      );
    } finally {
      setLoading(false);
    }
  });

// Form validation
function validateForm(data) {
  // Username validation
  if (data.username.length < 3 || data.username.length > 50) {
    showMessage('Username must be between 3 and 50 characters.', 'error');
    return false;
  }

  if (!/^[a-zA-Z0-9_]+$/.test(data.username)) {
    showMessage(
      'Username can only contain letters, numbers, and underscores.',
      'error'
    );
    return false;
  }

  // Email validation
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(data.email)) {
    showMessage('Please enter a valid email address.', 'error');
    return false;
  }

  // Password validation
  if (data.password.length < 8) {
    showMessage('Password must be at least 8 characters long.', 'error');
    return false;
  }

  const passwordStrength = checkPasswordStrength(data.password);
  if (passwordStrength < 3) {
    showMessage(
      'Password is too weak. Please include uppercase, lowercase, numbers, and special characters.',
      'error'
    );
    return false;
  }

  // Confirm password validation
  if (data.password !== data.confirmPassword) {
    showMessage('Passwords do not match.', 'error');
    return false;
  }

  return true;
}

// Password strength checker
function checkPasswordStrength(password) {
  let score = 0;

  // Length check
  if (password.length >= 8) score++;

  // Character type checks
  if (/[a-z]/.test(password)) score++;
  if (/[A-Z]/.test(password)) score++;
  if (/[0-9]/.test(password)) score++;
  if (/[^a-zA-Z0-9]/.test(password)) score++;

  return score;
}

// Update password strength meter
function updatePasswordStrength() {
  const password = document.getElementById('password').value;
  const strengthFill = document.getElementById('strengthFill');

  if (!password) {
    strengthFill.className = 'strength-fill';
    return;
  }

  const strength = checkPasswordStrength(password);

  strengthFill.className = 'strength-fill';
  if (strength >= 2) strengthFill.classList.add('strength-weak');
  if (strength >= 3) strengthFill.classList.add('strength-fair');
  if (strength >= 4) strengthFill.classList.add('strength-good');
  if (strength >= 5) strengthFill.classList.add('strength-strong');
}

// Check password match
function checkPasswordMatch() {
  const password = document.getElementById('password').value;
  const confirmPassword =
    document.getElementById('confirmPassword').value;
  const matchDiv = document.getElementById('passwordMatch');

  if (!confirmPassword) {
    matchDiv.textContent = '';
    return;
  }

  if (password === confirmPassword) {
    matchDiv.textContent = '✓ Passwords match';
    matchDiv.style.color = '#38a169';
  } else {
    matchDiv.textContent = '✗ Passwords do not match';
    matchDiv.style.color = '#f56565';
  }
}

// Password toggle function
function togglePassword(fieldId) {
  const passwordInput = document.getElementById(fieldId);
  const toggleBtn = passwordInput.nextElementSibling;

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
  const button = document.getElementById('registerButton');
  const buttonText = document.getElementById('buttonText');

  if (isLoading) {
    loading.classList.add('show');
    buttonText.style.opacity = '0';
    button.disabled = true;
  } else {
    loading.classList.remove('show');
    buttonText.style.opacity = '1';
    button.disabled = false;
  }
}

// Event listeners for real-time validation
document
  .getElementById('password')
  .addEventListener('input', updatePasswordStrength);
document
  .getElementById('confirmPassword')
  .addEventListener('input', checkPasswordMatch);
document
  .getElementById('password')
  .addEventListener('input', checkPasswordMatch);

// Handle Enter key
document.addEventListener('keypress', function (e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    document
      .getElementById('registerForm')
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
      .then((response) => {
        if (response.ok) {
          window.location.href = '/';
        }
      })
      .catch(() => {
        // Token invalid, remove it
        localStorage.removeItem('auth_token');
      });
  }
});
