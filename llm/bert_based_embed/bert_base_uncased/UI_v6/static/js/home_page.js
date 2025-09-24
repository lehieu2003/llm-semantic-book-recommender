let currentUser = null;

// Initialize page
document.addEventListener('DOMContentLoaded', function () {
  checkAuthStatus();
  loadHomePageData();
});

// Check authentication status
async function checkAuthStatus() {
  const token = localStorage.getItem('auth_token');

  if (token) {
    try {
      const response = await fetch('/api/auth/profile', {
        headers: {
          Authorization: 'Bearer ' + token,
        },
      });

      if (response.ok) {
        const result = await response.json();
        if (result.success) {
          currentUser = result.user;
          updateAuthUI(true);
          loadPersonalizedRecommendations();
        }
      } else {
        localStorage.removeItem('auth_token');
        updateAuthUI(false);
      }
    } catch (error) {
      console.error('Auth check failed:', error);
      updateAuthUI(false);
    }
  } else {
    updateAuthUI(false);
  }
}

// Update authentication UI
function updateAuthUI(isLoggedIn) {
  const authSection = document.getElementById('authSection');

  if (isLoggedIn && currentUser) {
    authSection.innerHTML = `
              <div class="user-profile">
                  <button class="btn btn-primary" onclick="toggleProfileDropdown()">
                      👤 ${currentUser.username}
                  </button>
                  <div class="profile-dropdown" id="profileDropdown">
                      <div class="profile-info">
                          <strong>${
                            currentUser.full_name || currentUser.username
                          }</strong><br>
                          <small>${currentUser.email}</small>
                      </div>
                      <div class="profile-menu">
                          <a href="/chat">💬 Chat với AI</a>
                          <a href="#" onclick="viewProfile()">👤 Hồ sơ cá nhân</a>
                          <a href="#" onclick="viewMyBooks()">📚 Sách của tôi</a>
                          ${
                            currentUser.role === 'admin'
                              ? '<a href="/admin">⚙️ Quản trị</a>'
                              : ''
                          }
                          <a href="#" onclick="logout()">🚪 Đăng xuất</a>
                      </div>
                  </div>
              </div>
          `;

    // Show personalized section
    document.getElementById('personalizedSection').style.display =
      'block';
  } else {
    authSection.innerHTML = `
              <div class="auth-buttons">
                  <a href="/login" class="btn btn-secondary">Đăng nhập</a>
                  <a href="/register" class="btn btn-primary">Đăng ký</a>
              </div>
          `;
  }
}

// Toggle profile dropdown
function toggleProfileDropdown() {
  const dropdown = document.getElementById('profileDropdown');
  dropdown.classList.toggle('show');
}

// Close dropdown when clicking outside
document.addEventListener('click', function (event) {
  const dropdown = document.getElementById('profileDropdown');
  const userProfile = document.querySelector('.user-profile');

  if (dropdown && userProfile && !userProfile.contains(event.target)) {
    dropdown.classList.remove('show');
  }
});

// Load home page data
async function loadHomePageData() {
  await Promise.all([
    loadStats(),
    loadNewReleases(),
    loadBestsellers(),
    loadTopRated(),
  ]);
}

// Load statistics
async function loadStats() {
  try {
    const response = await fetch('/api/home/stats');
    if (response.ok) {
      const stats = await response.json();

      document.getElementById('totalBooks').textContent =
        stats.total_books || '5,000+';
      document.getElementById('totalUsers').textContent =
        stats.active_users || '1,200+';
      document.getElementById('totalRecommendations').textContent =
        stats.recommendations_served || '10,000+';
    }
  } catch (error) {
    console.error('Failed to load stats:', error);
    // Use fallback numbers
    document.getElementById('totalBooks').textContent = '5,000+';
    document.getElementById('totalUsers').textContent = '1,200+';
    document.getElementById('totalRecommendations').textContent =
      '10,000+';
  }
}

// Load new releases
async function loadNewReleases() {
  try {
    const response = await fetch('/api/home/new-releases?limit=8');
    if (response.ok) {
      const result = await response.json();
      displayBooks(result || [], 'newReleases');
    } else {
      throw new Error('Failed to load');
    }
  } catch (error) {
    console.error('Failed to load new releases:', error);
    displayErrorMessage('newReleases', 'Không thể tải sách mới');
  }
}

// Load bestsellers
async function loadBestsellers() {
  try {
    const response = await fetch('/api/home/bestsellers?limit=8');
    if (response.ok) {
      const result = await response.json();
      displayBooks(result || [], 'bestsellers');
    } else {
      throw new Error('Failed to load');
    }
  } catch (error) {
    console.error('Failed to load bestsellers:', error);
    displayErrorMessage('bestsellers', 'Không thể tải bestsellers');
  }
}

// Load top rated books
async function loadTopRated() {
  try {
    const response = await fetch('/api/home/top-rated?limit=8');
    if (response.ok) {
      const result = await response.json();
      displayBooks(result || [], 'topRated');
    } else {
      throw new Error('Failed to load');
    }
  } catch (error) {
    console.error('Failed to load top rated:', error);
    displayErrorMessage(
      'topRated',
      'Không thể tải sách được đánh giá cao'
    );
  }
}

// Load personalized recommendations
async function loadPersonalizedRecommendations() {
  if (!currentUser) return;

  try {
    const response = await fetch('/api/home/personalized', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      displayBooks(result || [], 'personalizedBooks');
    } else {
      throw new Error('Failed to load');
    }
  } catch (error) {
    console.error('Failed to load personalized recommendations:', error);
    displayErrorMessage(
      'personalizedBooks',
      'Không thể tải gợi ý cá nhân hóa'
    );
  }
}

// Display books in grid
function displayBooks(books, containerId) {
  const container = document.getElementById(containerId);

  if (!books || books.length === 0) {
    container.innerHTML =
      '<p style="text-align: center; color: #6c757d;">Không có sách để hiển thị</p>';
    return;
  }

  container.innerHTML = books
    .map(
      (book) => `
          <div class="book-card" onclick="viewBookDetail('${
            book.isbn13 || book.id
          }')">
              <img src="${book.thumbnail}" 
                    alt="${book.title}" 
                    class="book-cover"
                    >
              <div class="book-info">
                  <h3 class="book-title">${book.title}</h3>
                  <p class="book-author">${
                    book.authors || 'Tác giả không xác định'
                  }</p>
                  <div class="book-rating">
                      <span class="stars">${generateStars(
                        book.average_rating || 0
                      )}</span>
                      <span>${(book.average_rating || 0).toFixed(
                        1
                      )}</span>
                  </div>
              </div>
          </div>
      `
    )
    .join('');
}

// Display error message
function displayErrorMessage(containerId, message) {
  const container = document.getElementById(containerId);
  container.innerHTML = `<p style="text-align: center; color: #dc3545;">${message}</p>`;
}

// Generate star rating
function generateStars(rating) {
  const fullStars = Math.floor(rating);
  const hasHalfStar = rating % 1 >= 0.5;
  const emptyStars = 5 - fullStars - (hasHalfStar ? 1 : 0);

  return (
    '★'.repeat(fullStars) +
    (hasHalfStar ? '☆' : '') +
    '☆'.repeat(emptyStars)
  );
}

// Search functions
function performSearch() {
  const query = document.getElementById('headerSearch').value.trim();
  if (query) {
    window.location.href = `/chat?q=${encodeURIComponent(query)}`;
  }
}

function performHeroSearch() {
  const query = document.getElementById('heroSearch').value.trim();
  if (query) {
    window.location.href = `/chat?q=${encodeURIComponent(query)}`;
  }
}

// Handle Enter key in search boxes
document
  .getElementById('headerSearch')
  .addEventListener('keypress', function (e) {
    if (e.key === 'Enter') {
      performSearch();
    }
  });

document
  .getElementById('heroSearch')
  .addEventListener('keypress', function (e) {
    if (e.key === 'Enter') {
      performHeroSearch();
    }
  });

// Category exploration
function exploreCategory(category) {
  window.location.href = `/chat?q=${encodeURIComponent(
    category + ' books'
  )}`;
}

// Book detail view
function viewBookDetail(bookId) {
  window.location.href = `/book/${bookId}`;
}

// Profile functions
function viewProfile() {
  window.location.href = '/profile';
}

function viewMyBooks() {
  window.location.href = '/my-books';
}

// Logout function
async function logout() {
  try {
    const response = await fetch('/api/auth/logout', {
      method: 'POST',
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    localStorage.removeItem('auth_token');
    currentUser = null;
    updateAuthUI(false);

    // Hide personalized section
    document.getElementById('personalizedSection').style.display = 'none';

    // Optionally redirect to login page
    // window.location.href = '/login';
  } catch (error) {
    console.error('Logout failed:', error);
    // Still remove token and update UI
    localStorage.removeItem('auth_token');
    currentUser = null;
    updateAuthUI(false);
  }
}

// Add scroll effects
window.addEventListener('scroll', function () {
  const header = document.querySelector('.header');
  if (window.scrollY > 100) {
    header.style.background =
      'linear-gradient(135deg, rgba(102, 126, 234, 0.95) 0%, rgba(118, 75, 162, 0.95) 100%)';
    header.style.backdropFilter = 'blur(10px)';
  } else {
    header.style.background =
      'linear-gradient(135deg, var(--primary-color) 0%, var(--secondary-color) 100%)';
    header.style.backdropFilter = 'none';
  }
});

// Add fade-in animation to elements when they come into view
const observerOptions = {
  threshold: 0.1,
  rootMargin: '0px 0px -100px 0px',
};

const observer = new IntersectionObserver(function (entries) {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add('fade-in');
    }
  });
}, observerOptions);

// Observe all sections
document.querySelectorAll('.section, .features').forEach((section) => {
  observer.observe(section);
});
