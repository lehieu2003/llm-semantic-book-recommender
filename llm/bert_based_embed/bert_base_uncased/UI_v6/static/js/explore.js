// Global variables
let currentUser = null;
let currentPage = 1;
let currentLimit = 20;
let currentSort = 'rating';
let totalPages = 1;
let isLoading = false;

// Initialize page
document.addEventListener('DOMContentLoaded', function () {
  checkAuthStatus();
  loadTrendingBooks();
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
      <div class="auth-buttons">
        <a href="/chat" class="btn btn-primary">💬 Chat</a>
        <a href="/my-books" class="btn btn-primary">📚 Sách của tôi</a>
      </div>
    `;
  } else {
    authSection.innerHTML = `
      <div class="auth-buttons">
        <a href="/login" class="btn btn-primary">Đăng nhập</a>
      </div>
    `;
  }
}

// Load trending books
async function loadTrendingBooks(page = 1) {
  if (isLoading) return;

  isLoading = true;
  const container = document.getElementById('trendingBooks');

  if (page === 1) {
    container.innerHTML = `
      <div class="loading">
        <div class="spinner"></div>
        Đang tải sách xu hướng...
      </div>
    `;
  }

  try {
    const response = await fetch(
      `/api/explore/trending?page=${page}&limit=${currentLimit}&sort=${currentSort}`
    );

    if (response.ok) {
      const data = await response.json();
      displayBooks(data.books, 'trendingBooks');
      updatePagination(data.pagination);
      updateStats(data.pagination);
    } else {
      container.innerHTML = `
        <div class="loading">
          ❌ Không thể tải danh sách sách
        </div>
      `;
    }
  } catch (error) {
    console.error('Failed to load trending books:', error);
    container.innerHTML = `
      <div class="loading">
        ❌ Có lỗi xảy ra khi tải dữ liệu
      </div>
    `;
  } finally {
    isLoading = false;
  }
}

// Display books in grid
function displayBooks(books, containerId) {
  const container = document.getElementById(containerId);

  if (!books || books.length === 0) {
    container.innerHTML = `
      <div class="loading">
        📚 Không tìm thấy sách nào
      </div>
    `;
    return;
  }

  const booksHTML = books
    .map(
      (book) => `
    <div class="book-card" onclick="viewBookDetail('${book.isbn13}')">
      <img 
        src="${book.thumbnail || '/static/cover-not-found.jpg'}" 
        alt="${book.title}"
        class="book-cover"
        onerror="this.src='/static/cover-not-found.jpg'"
      />
      <div class="book-info">
        <h3 class="book-title">${book.title}</h3>
        <p class="book-author">${book.authors}</p>
        <div class="book-rating">
          <span class="stars">${generateStars(book.average_rating)}</span>
          <span>${book.average_rating}</span>
          <span class="rating-count">(${book.ratings_count || 0})</span>
        </div>
      </div>
    </div>
  `
    )
    .join('');

  container.innerHTML = booksHTML;
}

// Generate star rating
function generateStars(rating) {
  const fullStars = Math.floor(rating);
  const hasHalfStar = rating % 1 >= 0.5;
  const emptyStars = 5 - fullStars - (hasHalfStar ? 1 : 0);

  return (
    '⭐'.repeat(fullStars) +
    (hasHalfStar ? '⭐' : '') +
    '☆'.repeat(emptyStars)
  );
}

// Update pagination
function updatePagination(pagination) {
  const paginationContainer = document.getElementById('pagination');
  currentPage = pagination.current_page;
  totalPages = pagination.total_pages;

  if (totalPages <= 1) {
    paginationContainer.style.display = 'none';
    return;
  }

  paginationContainer.style.display = 'flex';

  let paginationHTML = '';

  // Previous button
  paginationHTML += `
    <button class="pagination-btn" onclick="changePage(${
      currentPage - 1
    })" ${currentPage === 1 ? 'disabled' : ''}>
      ← Trước
    </button>
  `;

  // Page numbers
  const startPage = Math.max(1, currentPage - 2);
  const endPage = Math.min(totalPages, currentPage + 2);

  for (let i = startPage; i <= endPage; i++) {
    paginationHTML += `
      <button class="pagination-btn ${
        i === currentPage ? 'active' : ''
      }" onclick="changePage(${i})">
        ${i}
      </button>
    `;
  }

  // Next button
  paginationHTML += `
    <button class="pagination-btn" onclick="changePage(${
      currentPage + 1
    })" ${currentPage === totalPages ? 'disabled' : ''}>
      Tiếp →
    </button>
  `;

  paginationContainer.innerHTML = paginationHTML;
}

// Update stats
function updateStats(pagination) {
  document.getElementById('totalBooks').textContent =
    pagination.total_books || 0;
  document.getElementById('currentPage').textContent =
    pagination.current_page || 1;
  document.getElementById('totalPages').textContent =
    pagination.total_pages || 1;
}

// Change page
function changePage(page) {
  if (page < 1 || page > totalPages || page === currentPage) return;

  currentPage = page;
  loadTrendingBooks(page);

  // Scroll to top
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

// Apply sorting
function applySorting() {
  const sortSelect = document.getElementById('sortSelect');
  currentSort = sortSelect.value;
  currentPage = 1;
  loadTrendingBooks(1);
}

// Change limit
function changeLimit() {
  const limitSelect = document.getElementById('limitSelect');
  currentLimit = parseInt(limitSelect.value);
  currentPage = 1;
  loadTrendingBooks(1);
}

// Perform search
function performSearch() {
  const searchInput = document.getElementById('searchInput');
  const query = searchInput.value.trim();

  if (query) {
    // Redirect to search results page
    window.location.href = `/search?q=${encodeURIComponent(query)}`;
  }
}

// Handle Enter key in search box
document
  .getElementById('searchInput')
  .addEventListener('keypress', function (e) {
    if (e.key === 'Enter') {
      performSearch();
    }
  });

// View book detail
function viewBookDetail(isbn13) {
  window.location.href = `/book/${isbn13}`;
}
