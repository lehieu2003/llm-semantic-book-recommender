// Session management module
class SessionManager {
    constructor() {
        this.sessionCheckInterval = 5 * 60 * 1000; // 5 minutes
        this.warningThreshold = 10 * 60 * 1000; // 10 minutes before expiry
        this.sessionTimer = null;
        this.warningShown = false;
        
        this.initializeSessionMonitoring();
    }

    initializeSessionMonitoring() {
        // Check session status periodically
        this.sessionTimer = setInterval(() => {
            this.checkSessionStatus();
        }, this.sessionCheckInterval);
        
        // Check session status on page load
        this.checkSessionStatus();
        
        // Reset warning flag on user activity
        document.addEventListener('click', () => this.resetWarning());
        document.addEventListener('keypress', () => this.resetWarning());
    }

    async checkSessionStatus() {
        try {
            const response = await fetch('/api/auth/session-status');
            if (response.ok) {
                const data = await response.json();
                
                if (!data.valid) {
                    this.handleSessionExpired();
                } else if (data.expires_in && data.expires_in < this.warningThreshold && !this.warningShown) {
                    this.showSessionWarning(data.expires_in);
                }
            } else if (response.status === 401) {
                this.handleSessionExpired();
            }
        } catch (error) {
            console.error('Error checking session status:', error);
        }
    }

    showSessionWarning(expiresIn) {
        this.warningShown = true;
        const minutes = Math.ceil(expiresIn / (60 * 1000));
        
        const warning = document.createElement('div');
        warning.className = 'session-warning';
        warning.innerHTML = `
            <div class="warning-content">
                <p>Your session will expire in ${minutes} minutes.</p>
                <button onclick="sessionManager.extendSession()" class="btn btn-primary">Extend Session</button>
                <button onclick="this.parentElement.parentElement.remove()" class="btn btn-secondary">Dismiss</button>
            </div>
        `;
        
        document.body.appendChild(warning);
        
        // Auto-remove warning after 30 seconds
        setTimeout(() => {
            if (warning.parentElement) {
                warning.remove();
            }
        }, 30000);
    }

    async extendSession() {
        try {
            const response = await fetch('/api/auth/extend-session', {
                method: 'POST'
            });
            
            if (response.ok) {
                this.warningShown = false;
                this.removeWarnings();
                this.showNotification('Session extended successfully', 'success');
            } else {
                throw new Error('Failed to extend session');
            }
        } catch (error) {
            console.error('Error extending session:', error);
            this.showNotification('Failed to extend session', 'error');
        }
    }

    handleSessionExpired() {
        this.clearSessionTimer();
        this.showSessionExpiredModal();
    }

    showSessionExpiredModal() {
        const modal = document.createElement('div');
        modal.className = 'session-expired-modal';
        modal.innerHTML = `
            <div class="modal-content">
                <h3>Session Expired</h3>
                <p>Your session has expired. Please log in again to continue.</p>
                <button onclick="window.location.href='/login'" class="btn btn-primary">Log In</button>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Prevent modal from being closed
        modal.addEventListener('click', (e) => {
            e.stopPropagation();
        });
    }

    resetWarning() {
        this.warningShown = false;
    }

    removeWarnings() {
        const warnings = document.querySelectorAll('.session-warning');
        warnings.forEach(warning => warning.remove());
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        // Auto-remove notification after 3 seconds
        setTimeout(() => {
            if (notification.parentElement) {
                notification.remove();
            }
        }, 3000);
    }

    clearSessionTimer() {
        if (this.sessionTimer) {
            clearInterval(this.sessionTimer);
            this.sessionTimer = null;
        }
    }

    // Call this when user logs out
    logout() {
        this.clearSessionTimer();
        fetch('/api/auth/logout', { method: 'POST' })
            .then(() => {
                window.location.href = '/login';
            })
            .catch(error => {
                console.error('Logout error:', error);
                window.location.href = '/login';
            });
    }

    // Cleanup when page unloads
    destroy() {
        this.clearSessionTimer();
    }
}

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.sessionManager) {
        window.sessionManager.destroy();
    }
});

// Export for use in other modules
window.SessionManager = SessionManager;
