// Global variables
let currentUser = null;
let libraryStats = null;

// Initialize page
document.addEventListener('DOMContentLoaded', function () {
  checkAuthAndLoadData();
});

// Check authentication and load data
async function checkAuthAndLoadData() {
  const token = localStorage.getItem('auth_token');
  if (!token) {
    window.location.href = '/login';
    return;
  }

  try {
    // Check auth status
    const response = await fetch('/api/auth/verify', {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    });

    if (response.ok) {
      const result = await response.json();
      currentUser = result.user;
      loadLibraryData();
    } else {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
  } catch (error) {
    console.error('Auth check failed:', error);
    window.location.href = '/login';
  }
}

// Load library data
async function loadLibraryData() {
  await Promise.all([
    loadBookshelfStats(),
    loadFavoritesStats(),
    loadRecentActivity(),
  ]);
  updateNavigationCounts();
  displayStats();
}

// Load bookshelf statistics
async function loadBookshelfStats() {
  try {
    const response = await fetch('/api/bookshelf/stats', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      libraryStats = { ...libraryStats, bookshelf: result.stats };
    }
  } catch (error) {
    console.error('Failed to load bookshelf stats:', error);
  }
}

// Load favorites statistics
async function loadFavoritesStats() {
  try {
    const response = await fetch('/api/favorites/stats', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      libraryStats = { ...libraryStats, favorites: result.stats };
    }
  } catch (error) {
    console.error('Failed to load favorites stats:', error);
  }
}

// Update navigation counts
function updateNavigationCounts() {
  if (libraryStats?.bookshelf) {
    document.getElementById('bookshelfCount').textContent = `(${
      libraryStats.bookshelf.total || 0
    })`;
  }

  if (libraryStats?.favorites) {
    document.getElementById('favoritesCount').textContent = `(${
      libraryStats.favorites.total_favorites || 0
    })`;
  }
}

// Display statistics
function displayStats() {
  const statsSection = document.getElementById('statsSection');

  if (
    !libraryStats ||
    (!libraryStats.bookshelf && !libraryStats.favorites)
  ) {
    statsSection.innerHTML = `
      <div class="stat-card">
        <div class="stat-icon">📚</div>
        <div class="stat-number">0</div>
        <div class="stat-label">Sách trong kệ</div>
        <div class="stat-description">Bắt đầu xây dựng thư viện của bạn</div>
      </div>
    `;
    return;
  }

  let statsHTML = '';

  // Bookshelf stats
  if (libraryStats.bookshelf) {
    const bookshelf = libraryStats.bookshelf;
    statsHTML += `
      <div class="stat-card">
        <div class="stat-icon">📚</div>
        <div class="stat-number">${bookshelf.total || 0}</div>
        <div class="stat-label">Tổng sách trong kệ</div>
        <div class="stat-description">Bộ sưu tập của bạn</div>
      </div>
      
      <div class="stat-card">
        <div class="stat-icon">📖</div>
        <div class="stat-number">${bookshelf.currently_reading || 0}</div>
        <div class="stat-label">Đang đọc</div>
        <div class="stat-description">Sách hiện tại</div>
      </div>
      
      <div class="stat-card">
        <div class="stat-icon">✅</div>
        <div class="stat-number">${bookshelf.read || 0}</div>
        <div class="stat-label">Đã đọc xong</div>
        <div class="stat-description">Hoàn thành</div>
      </div>
      
      <div class="stat-card">
        <div class="stat-icon">📝</div>
        <div class="stat-number">${bookshelf.want_to_read || 0}</div>
        <div class="stat-label">Muốn đọc</div>
        <div class="stat-description">Danh sách chờ</div>
      </div>
    `;
  }

  // Favorites stats
  if (libraryStats.favorites) {
    const favorites = libraryStats.favorites;
    statsHTML += `
      <div class="stat-card">
        <div class="stat-icon">❤️</div>
        <div class="stat-number">${favorites.total_favorites || 0}</div>
        <div class="stat-label">Sách yêu thích</div>
        <div class="stat-description">Những cuốn sách đặc biệt</div>
      </div>
      
      <div class="stat-card">
        <div class="stat-icon">🏷️</div>
        <div class="stat-number">${favorites.total_tags || 0}</div>
        <div class="stat-label">Tags sử dụng</div>
        <div class="stat-description">Phân loại yêu thích</div>
      </div>
    `;
  }

  statsSection.innerHTML = statsHTML;
}

// Load recent activity
async function loadRecentActivity() {
  const activityContainer = document.getElementById('recentActivity');

  try {
    // This would be implemented when we have activity tracking
    // For now, show a placeholder
    setTimeout(() => {
      activityContainer.innerHTML = `
        <div class="activity-item">
          <div class="activity-icon">📚</div>
          <div class="activity-content">
            <div class="activity-text">Chào mừng đến với thư viện cá nhân!</div>
            <div class="activity-time">Hôm nay</div>
          </div>
        </div>
        <div class="activity-item">
          <div class="activity-icon">🎯</div>
          <div class="activity-content">
            <div class="activity-text">Bắt đầu thêm sách vào kệ và danh sách yêu thích</div>
            <div class="activity-time">Hôm nay</div>
          </div>
        </div>
        <div class="activity-item">
          <div class="activity-icon">💡</div>
          <div class="activity-content">
            <div class="activity-text">Sử dụng AI chat để tìm gợi ý sách phù hợp</div>
            <div class="activity-time">Hôm nay</div>
          </div>
        </div>
      `;
    }, 1000);
  } catch (error) {
    console.error('Failed to load recent activity:', error);
    activityContainer.innerHTML = `
      <div class="activity-item">
        <div class="activity-icon">❌</div>
        <div class="activity-content">
          <div class="activity-text">Không thể tải hoạt động gần đây</div>
          <div class="activity-time">Vừa xong</div>
        </div>
      </div>
    `;
  }
}

// Refresh activity
function refreshActivity() {
  document.getElementById('recentActivity').innerHTML = `
    <div class="loading">
      <div class="spinner"></div>
      <p>Đang làm mới...</p>
    </div>
  `;
  loadRecentActivity();
}

// Scroll to stats
function scrollToStats() {
  document.getElementById('statsSection').scrollIntoView({
    behavior: 'smooth',
    block: 'start',
  });
}
