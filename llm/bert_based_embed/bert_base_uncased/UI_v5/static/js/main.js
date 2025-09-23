// Main application initialization
document.addEventListener('DOMContentLoaded', function() {
    // Initialize global managers
    window.uiManager = new UIManager();
    window.sessionManager = new SessionManager();
    window.authManager = new AuthManager();
    
    // Initialize chat manager on chat pages
    if (document.getElementById('messageContainer')) {
        window.chatManager = new ChatManager();
    }
    
    // Initialize admin functionality if on admin page
    if (document.querySelector('.admin-dashboard')) {
        initializeAdminDashboard();
    }
    
    // Initialize book management if on books page
    if (document.querySelector('.books-management')) {
        initializeBookManagement();
    }
    
    // Global error handling
    window.addEventListener('error', function(event) {
        console.error('Global error:', event.error);
        if (window.uiManager) {
            window.uiManager.showNotification('An unexpected error occurred', 'error');
        }
    });
    
    // Handle unhandled promise rejections
    window.addEventListener('unhandledrejection', function(event) {
        console.error('Unhandled promise rejection:', event.reason);
        if (window.uiManager) {
            window.uiManager.showNotification('An unexpected error occurred', 'error');
        }
    });
    
    // Initialize keyboard shortcuts
    initializeKeyboardShortcuts();
    
    // Initialize responsive features
    initializeResponsiveFeatures();
    
    console.log('Application initialized successfully');
});

function initializeAdminDashboard() {
    // User management functionality
    const userTable = document.querySelector('.user-table');
    if (userTable) {
        initializeUserManagement();
    }
    
    // Statistics updates
    const statsContainer = document.querySelector('.admin-stats');
    if (statsContainer) {
        loadAdminStats();
        setInterval(loadAdminStats, 60000); // Update every minute
    }
    
    // System health monitoring
    initializeSystemMonitoring();
}

function initializeUserManagement() {
    // Add event listeners for user actions
    document.addEventListener('click', async function(event) {
        const target = event.target;
        
        if (target.classList.contains('toggle-user-status')) {
            const userId = target.dataset.userId;
            const isActive = target.dataset.active === 'true';
            await toggleUserStatus(userId, !isActive);
        }
        
        if (target.classList.contains('delete-user')) {
            const userId = target.dataset.userId;
            const userName = target.dataset.userName;
            
            const confirmed = await showConfirmDialog(
                `Are you sure you want to delete user "${userName}"?`,
                'This action cannot be undone.'
            );
            
            if (confirmed) {
                await deleteUser(userId);
            }
        }
        
        if (target.classList.contains('reset-user-password')) {
            const userId = target.dataset.userId;
            const userName = target.dataset.userName;
            await resetUserPassword(userId, userName);
        }
    });
}

async function toggleUserStatus(userId, isActive) {
    try {
        const response = await fetch(`/api/admin/users/${userId}/toggle-status`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ active: isActive })
        });
        
        if (response.ok) {
            window.uiManager.showNotification(
                `User ${isActive ? 'activated' : 'deactivated'} successfully`,
                'success'
            );
            // Reload user table
            location.reload();
        } else {
            throw new Error('Failed to toggle user status');
        }
    } catch (error) {
        console.error('Error toggling user status:', error);
        window.uiManager.showNotification('Failed to update user status', 'error');
    }
}

async function deleteUser(userId) {
    try {
        const response = await fetch(`/api/admin/users/${userId}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            window.uiManager.showNotification('User deleted successfully', 'success');
            // Reload user table
            location.reload();
        } else {
            throw new Error('Failed to delete user');
        }
    } catch (error) {
        console.error('Error deleting user:', error);
        window.uiManager.showNotification('Failed to delete user', 'error');
    }
}

async function resetUserPassword(userId, userName) {
    try {
        const response = await fetch(`/api/admin/users/${userId}/reset-password`, {
            method: 'POST'
        });
        
        if (response.ok) {
            const data = await response.json();
            
            // Show new password in a modal
            window.uiManager.showModal(`
                <p>Password reset for user <strong>${userName}</strong></p>
                <p>New temporary password: <code>${data.new_password}</code></p>
                <p class="text-sm text-gray-600">The user should change this password on their next login.</p>
            `, {
                title: 'Password Reset Successful',
                buttons: [
                    { text: 'Close', class: 'btn-primary' }
                ]
            });
        } else {
            throw new Error('Failed to reset password');
        }
    } catch (error) {
        console.error('Error resetting password:', error);
        window.uiManager.showNotification('Failed to reset password', 'error');
    }
}

async function loadAdminStats() {
    try {
        const response = await fetch('/api/admin/stats');
        if (response.ok) {
            const stats = await response.json();
            updateStatsDisplay(stats);
        }
    } catch (error) {
        console.error('Error loading admin stats:', error);
    }
}

function updateStatsDisplay(stats) {
    const statsElements = {
        'total-users': stats.total_users,
        'active-users': stats.active_users,
        'total-chats': stats.total_chats,
        'total-books': stats.total_books,
        'server-uptime': stats.uptime
    };
    
    Object.entries(statsElements).forEach(([id, value]) => {
        const element = document.getElementById(id);
        if (element) {
            element.textContent = value;
        }
    });
}

function initializeSystemMonitoring() {
    // Monitor system health
    setInterval(async () => {
        try {
            const response = await fetch('/api/admin/health');
            const health = await response.json();
            
            updateHealthIndicators(health);
        } catch (error) {
            console.error('Error checking system health:', error);
        }
    }, 30000); // Check every 30 seconds
}

function updateHealthIndicators(health) {
    const indicators = document.querySelectorAll('.health-indicator');
    indicators.forEach(indicator => {
        const service = indicator.dataset.service;
        if (health[service]) {
            indicator.className = `health-indicator ${health[service].status}`;
            indicator.title = health[service].message || health[service].status;
        }
    });
}

function initializeBookManagement() {
    // Book upload functionality
    const uploadForm = document.getElementById('bookUploadForm');
    if (uploadForm) {
        uploadForm.addEventListener('submit', handleBookUpload);
    }
    
    // Book search and filter
    const searchInput = document.getElementById('bookSearch');
    if (searchInput) {
        searchInput.addEventListener('input', window.uiManager.debounce(handleBookSearch, 300));
    }
    
    // Book actions (edit, delete)
    document.addEventListener('click', function(event) {
        const target = event.target;
        
        if (target.classList.contains('edit-book')) {
            const bookId = target.dataset.bookId;
            openBookEditModal(bookId);
        }
        
        if (target.classList.contains('delete-book')) {
            const bookId = target.dataset.bookId;
            const bookTitle = target.dataset.bookTitle;
            confirmDeleteBook(bookId, bookTitle);
        }
    });
}

async function handleBookUpload(event) {
    event.preventDefault();
    
    const formData = new FormData(event.target);
    const submitButton = event.target.querySelector('button[type="submit"]');
    
    submitButton.textContent = 'Uploading...';
    submitButton.disabled = true;
    
    try {
        const response = await fetch('/api/books/upload', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            window.uiManager.showNotification('Book uploaded successfully', 'success');
            event.target.reset();
            // Refresh book list
            location.reload();
        } else {
            const error = await response.json();
            throw new Error(error.error || 'Upload failed');
        }
    } catch (error) {
        console.error('Book upload error:', error);
        window.uiManager.showNotification(error.message, 'error');
    } finally {
        submitButton.textContent = 'Upload Book';
        submitButton.disabled = false;
    }
}

async function handleBookSearch(event) {
    const query = event.target.value.trim();
    
    try {
        const response = await fetch(`/api/books/search?q=${encodeURIComponent(query)}`);
        if (response.ok) {
            const books = await response.json();
            updateBookList(books);
        }
    } catch (error) {
        console.error('Book search error:', error);
    }
}

function updateBookList(books) {
    const bookList = document.querySelector('.book-list');
    if (!bookList) return;
    
    bookList.innerHTML = books.map(book => `
        <div class="book-item" data-book-id="${book.id}">
            <h4>${book.title}</h4>
            <p>by ${book.author || 'Unknown Author'}</p>
            <p class="book-category">${book.category || 'Uncategorized'}</p>
            <div class="book-actions">
                <button class="btn btn-sm btn-secondary edit-book" data-book-id="${book.id}">Edit</button>
                <button class="btn btn-sm btn-danger delete-book" data-book-id="${book.id}" data-book-title="${book.title}">Delete</button>
            </div>
        </div>
    `).join('');
}

function initializeKeyboardShortcuts() {
    document.addEventListener('keydown', function(event) {
        // Ctrl/Cmd + K for search
        if ((event.ctrlKey || event.metaKey) && event.key === 'k') {
            event.preventDefault();
            const searchInput = document.querySelector('input[type="search"], #bookSearch, #messageInput');
            if (searchInput) {
                searchInput.focus();
            }
        }
        
        // Escape to close modals
        if (event.key === 'Escape') {
            const activeModal = document.querySelector('.modal-overlay.visible');
            if (activeModal && window.uiManager) {
                window.uiManager.closeModal(activeModal);
            }
        }
        
        // Enter to send chat message (handled in ChatManager)
        // Ctrl/Cmd + Enter to force send in textarea
        if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
            if (window.chatManager && document.activeElement.id === 'messageInput') {
                event.preventDefault();
                window.chatManager.sendMessage();
            }
        }
    });
}

function initializeResponsiveFeatures() {
    // Handle window resize
    let resizeTimer;
    window.addEventListener('resize', function() {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function() {
            // Adjust chat container height on mobile
            const messageContainer = document.getElementById('messageContainer');
            if (messageContainer && window.innerWidth <= 768) {
                const windowHeight = window.innerHeight;
                const headerHeight = document.querySelector('header')?.offsetHeight || 0;
                const inputHeight = document.querySelector('.message-input-container')?.offsetHeight || 0;
                
                messageContainer.style.height = `${windowHeight - headerHeight - inputHeight - 20}px`;
            }
        }, 250);
    });
}

async function showConfirmDialog(title, message) {
    return new Promise((resolve) => {
        window.uiManager.showModal(`
            <p>${message}</p>
        `, {
            title: title,
            buttons: [
                {
                    text: 'Cancel',
                    class: 'btn-secondary',
                    onClick: () => resolve(false)
                },
                {
                    text: 'Confirm',
                    class: 'btn-danger',
                    onClick: () => resolve(true)
                }
            ]
        });
    });
}
