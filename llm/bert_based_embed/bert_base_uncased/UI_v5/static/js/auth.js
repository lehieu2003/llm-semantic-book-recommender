// Authentication utilities
class AuthManager {
    constructor() {
        this.loginForm = document.getElementById('loginForm');
        this.registerForm = document.getElementById('registerForm');
        this.logoutButtons = document.querySelectorAll('.logout-btn');
        
        this.initializeAuthForms();
        this.initializeLogoutButtons();
    }

    initializeAuthForms() {
        if (this.loginForm) {
            this.loginForm.addEventListener('submit', this.handleLogin.bind(this));
        }
        
        if (this.registerForm) {
            this.registerForm.addEventListener('submit', this.handleRegister.bind(this));
        }
        
        // Password visibility toggle
        this.initializePasswordToggle();
    }

    initializePasswordToggle() {
        const passwordToggles = document.querySelectorAll('.password-toggle');
        passwordToggles.forEach(toggle => {
            toggle.addEventListener('click', (e) => {
                const input = e.target.previousElementSibling;
                if (input && input.type === 'password') {
                    input.type = 'text';
                    e.target.textContent = '👁️';
                } else if (input) {
                    input.type = 'password';
                    e.target.textContent = '👁️‍🗨️';
                }
            });
        });
    }

    initializeLogoutButtons() {
        this.logoutButtons.forEach(button => {
            button.addEventListener('click', this.handleLogout.bind(this));
        });
    }

    async handleLogin(event) {
        event.preventDefault();
        
        const formData = new FormData(this.loginForm);
        const loginData = {
            username: formData.get('username'),
            password: formData.get('password'),
            remember_me: formData.get('remember_me') === 'on'
        };

        // Validate inputs
        if (!loginData.username || !loginData.password) {
            this.showAuthError('Please fill in all fields');
            return;
        }

        // Show loading state
        const submitButton = this.loginForm.querySelector('button[type="submit"]');
        const originalText = submitButton.textContent;
        submitButton.textContent = 'Signing in...';
        submitButton.disabled = true;

        try {
            const response = await fetch('/api/auth/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(loginData)
            });

            const data = await response.json();

            if (response.ok) {
                // Successful login
                this.showAuthSuccess('Login successful! Redirecting...');
                
                // Redirect after a short delay
                setTimeout(() => {
                    window.location.href = data.redirect_url || '/chat';
                }, 1000);
            } else {
                // Login failed
                this.showAuthError(data.error || 'Login failed. Please try again.');
            }
        } catch (error) {
            console.error('Login error:', error);
            this.showAuthError('Network error. Please check your connection and try again.');
        } finally {
            // Restore button state
            submitButton.textContent = originalText;
            submitButton.disabled = false;
        }
    }

    async handleRegister(event) {
        event.preventDefault();
        
        const formData = new FormData(this.registerForm);
        const registerData = {
            username: formData.get('username'),
            email: formData.get('email'),
            password: formData.get('password'),
            confirm_password: formData.get('confirm_password')
        };

        // Validate inputs
        if (!this.validateRegistration(registerData)) {
            return;
        }

        // Show loading state
        const submitButton = this.registerForm.querySelector('button[type="submit"]');
        const originalText = submitButton.textContent;
        submitButton.textContent = 'Creating account...';
        submitButton.disabled = true;

        try {
            const response = await fetch('/api/auth/register', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(registerData)
            });

            const data = await response.json();

            if (response.ok) {
                // Successful registration
                this.showAuthSuccess('Account created successfully! You can now log in.');
                
                // Redirect to login page after a short delay
                setTimeout(() => {
                    window.location.href = '/login';
                }, 2000);
            } else {
                // Registration failed
                this.showAuthError(data.error || 'Registration failed. Please try again.');
            }
        } catch (error) {
            console.error('Registration error:', error);
            this.showAuthError('Network error. Please check your connection and try again.');
        } finally {
            // Restore button state
            submitButton.textContent = originalText;
            submitButton.disabled = false;
        }
    }

    validateRegistration(data) {
        // Clear previous errors
        this.clearAuthErrors();

        let isValid = true;

        // Check required fields
        if (!data.username || !data.email || !data.password || !data.confirm_password) {
            this.showAuthError('Please fill in all fields');
            isValid = false;
        }

        // Validate username
        if (data.username && data.username.length < 3) {
            this.showAuthError('Username must be at least 3 characters long');
            isValid = false;
        }

        // Validate email
        if (data.email && !this.isValidEmail(data.email)) {
            this.showAuthError('Please enter a valid email address');
            isValid = false;
        }

        // Validate password
        if (data.password && data.password.length < 6) {
            this.showAuthError('Password must be at least 6 characters long');
            isValid = false;
        }

        // Check password confirmation
        if (data.password !== data.confirm_password) {
            this.showAuthError('Passwords do not match');
            isValid = false;
        }

        return isValid;
    }

    isValidEmail(email) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return emailRegex.test(email);
    }

    async handleLogout(event) {
        event.preventDefault();
        
        const button = event.target;
        button.textContent = 'Signing out...';
        button.disabled = true;

        try {
            const response = await fetch('/api/auth/logout', {
                method: 'POST'
            });

            if (response.ok) {
                // Clear session manager if available
                if (window.sessionManager) {
                    window.sessionManager.destroy();
                }
                
                // Redirect to login page
                window.location.href = '/login';
            } else {
                throw new Error('Logout failed');
            }
        } catch (error) {
            console.error('Logout error:', error);
            // Force redirect even if logout request fails
            window.location.href = '/login';
        }
    }

    showAuthError(message) {
        this.clearAuthErrors();
        
        const errorDiv = document.createElement('div');
        errorDiv.className = 'auth-error';
        errorDiv.textContent = message;
        
        // Find the appropriate form to show error in
        const activeForm = this.loginForm || this.registerForm;
        if (activeForm) {
            activeForm.insertBefore(errorDiv, activeForm.firstChild);
        }
    }

    showAuthSuccess(message) {
        this.clearAuthErrors();
        
        const successDiv = document.createElement('div');
        successDiv.className = 'auth-success';
        successDiv.textContent = message;
        
        // Find the appropriate form to show success in
        const activeForm = this.loginForm || this.registerForm;
        if (activeForm) {
            activeForm.insertBefore(successDiv, activeForm.firstChild);
        }
    }

    clearAuthErrors() {
        const errors = document.querySelectorAll('.auth-error, .auth-success');
        errors.forEach(error => error.remove());
    }

    // Check if user is authenticated
    async checkAuthStatus() {
        try {
            const response = await fetch('/api/auth/status');
            if (response.ok) {
                const data = await response.json();
                return data.authenticated;
            }
            return false;
        } catch (error) {
            console.error('Error checking auth status:', error);
            return false;
        }
    }

    // Get current user info
    async getCurrentUser() {
        try {
            const response = await fetch('/api/auth/user');
            if (response.ok) {
                return await response.json();
            }
            return null;
        } catch (error) {
            console.error('Error getting current user:', error);
            return null;
        }
    }

    // Password reset functionality
    async requestPasswordReset(email) {
        try {
            const response = await fetch('/api/auth/reset-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ email })
            });

            const data = await response.json();
            return { success: response.ok, message: data.message || data.error };
        } catch (error) {
            console.error('Password reset error:', error);
            return { success: false, message: 'Network error. Please try again.' };
        }
    }

    // Change password functionality
    async changePassword(currentPassword, newPassword) {
        try {
            const response = await fetch('/api/auth/change-password', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    current_password: currentPassword,
                    new_password: newPassword
                })
            });

            const data = await response.json();
            return { success: response.ok, message: data.message || data.error };
        } catch (error) {
            console.error('Change password error:', error);
            return { success: false, message: 'Network error. Please try again.' };
        }
    }
}

// Export for use in other modules
window.AuthManager = AuthManager;
