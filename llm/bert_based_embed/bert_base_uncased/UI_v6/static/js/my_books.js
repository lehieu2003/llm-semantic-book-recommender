let currentUser = null;
let currentTab = 'favorites';
let favorites = [];
let bookshelf = [];
let filteredBooks = [];
let editingBook = null;

// Initialize page
document.addEventListener('DOMContentLoaded', function () {
  checkAuth();
});

// Check authentication
async function checkAuth() {
  const token = localStorage.getItem('auth_token');
  if (!token) {
    window.location.href = '/login';
    return;
  }

  try {
    const response = await fetch('/api/auth/profile', {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    });

    if (response.ok) {
      const result = await response.json();
      currentUser = result.user;
      await loadData();
    } else {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
  } catch (error) {
    console.error('Auth check failed:', error);
    window.location.href = '/login';
  }
}

// Load all data
async function loadData() {
  // Load data first
  await Promise.all([loadFavorites(), loadBookshelf()]);
  // Then load stats after data is available
  await loadStats();
  applyFilters();
}

// Load favorites
async function loadFavorites() {
  try {
    const response = await fetch('/api/favorites', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      favorites = result.books || [];
    } else {
      favorites = [];
    }
  } catch (error) {
    console.error('Failed to load favorites:', error);
    favorites = [];
  }
}

// Load bookshelf
async function loadBookshelf() {
  try {
    const response = await fetch('/api/bookshelf', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (response.ok) {
      const result = await response.json();
      bookshelf = result.books || [];
    } else {
      bookshelf = [];
    }
  } catch (error) {
    console.error('Failed to load bookshelf:', error);
    bookshelf = [];
  }
}

// Load statistics
async function loadStats() {
  try {
    // Load bookshelf stats
    const bookshelfResponse = await fetch('/api/bookshelf/stats', {
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    if (bookshelfResponse.ok) {
      const bookshelfResult = await bookshelfResponse.json();
      const stats = bookshelfResult.stats || {};

      document.getElementById('totalBooks').textContent =
        stats.total_books || stats.total || 0;
      document.getElementById('currentlyReading').textContent =
        stats.currently_reading || 0;
      document.getElementById('readBooks').textContent =
        stats.read_books || stats.read || 0;
    }

    // Set favorites count (favorites array should be loaded by now)
    document.getElementById('favoriteCount').textContent = favorites
      ? favorites.length
      : 0;
  } catch (error) {
    console.error('Failed to load stats:', error);
    // Set default values on error
    document.getElementById('totalBooks').textContent = 0;
    document.getElementById('currentlyReading').textContent = 0;
    document.getElementById('readBooks').textContent = 0;
    document.getElementById('favoriteCount').textContent = 0;
  }
}

// Show tab
function showTab(tabName) {
  currentTab = tabName;

  // Update tab buttons
  document
    .querySelectorAll('.tab-btn')
    .forEach((btn) => btn.classList.remove('active'));
  event.target.classList.add('active');

  // Update tab panes
  document
    .querySelectorAll('.tab-pane')
    .forEach((pane) => pane.classList.remove('active'));
  document.getElementById(tabName).classList.add('active');

  applyFilters();
}

// Apply filters
function applyFilters() {
  const status = document.getElementById('statusFilter').value;
  const sortBy = document.getElementById('sortBy').value;
  const searchTerm = document
    .getElementById('searchInput')
    .value.toLowerCase();

  let books = currentTab === 'favorites' ? favorites : bookshelf;

  // Filter by status
  if (status && currentTab === 'bookshelf') {
    books = books.filter((book) => book.status === status);
  }

  // Search filter
  if (searchTerm) {
    books = books.filter(
      (book) =>
        book.title.toLowerCase().includes(searchTerm) ||
        book.authors.toLowerCase().includes(searchTerm)
    );
  }

  // Sort books
  books.sort((a, b) => {
    switch (sortBy) {
      case 'title':
        return a.title.localeCompare(b.title);
      case 'authors':
        return a.authors.localeCompare(b.authors);
      case 'rating':
        return (b.personal_rating || 0) - (a.personal_rating || 0);
      default: // added_at
        return (
          new Date(b.added_at || b.created_at) -
          new Date(a.added_at || a.created_at)
        );
    }
  });

  filteredBooks = books;
  displayBooks();
}

// Search books
function searchBooks() {
  applyFilters();
}

// Display books
function displayBooks() {
  const containerId =
    currentTab === 'favorites' ? 'favoritesContent' : 'bookshelfContent';
  const container = document.getElementById(containerId);

  if (filteredBooks.length === 0) {
    container.innerHTML = `
              <div class="empty-state">
                  <div class="empty-icon">${
                    currentTab === 'favorites' ? '❤️' : '📚'
                  }</div>
                  <h3>Chưa có sách nào</h3>
                  <p>${
                    currentTab === 'favorites'
                      ? 'Hãy thêm những cuốn sách yêu thích của bạn!'
                      : 'Hãy thêm sách vào tủ sách của bạn!'
                  }</p>
              </div>
          `;
    return;
  }

  const booksHTML = filteredBooks
    .map(
      (book) => `
          <div class="book-card">
              <img src="${book.thumbnail || '/cover-not-found.jpg'}" 
                    alt="${book.title}" class="book-cover" 
                    onerror="this.src='/cover-not-found.jpg'">
              <div class="book-info">
                  <h3 class="book-title">${book.title}</h3>
                  <p class="book-authors">${book.authors}</p>
                  
                  ${
                    currentTab === 'bookshelf'
                      ? `
                      <span class="book-status status-${book.status}">
                          ${getStatusIcon(book.status)} ${getStatusText(
                          book.status
                        )}
                      </span>
                  `
                      : `
                      <span class="book-status status-favorite">
                          ❤️ Yêu thích
                      </span>
                  `
                  }
                  
                  ${
                    book.personal_rating
                      ? `
                      <div class="book-rating">
                          <span>⭐ ${book.personal_rating}/5</span>
                      </div>
                  `
                      : ''
                  }
                  
                  ${
                    book.notes
                      ? `
                      <p class="book-notes">"${book.notes}"</p>
                  `
                      : ''
                  }
                  
                  <div class="book-actions">
                      <button class="btn btn-primary btn-small" onclick="viewBookDetail('${
                        book.isbn13
                      }')">
                          👁️ Xem chi tiết
                      </button>
                      <button class="btn btn-secondary btn-small" onclick="editBook('${
                        book.isbn13
                      }')">
                          ✏️ Chỉnh sửa
                      </button>
                      <button class="btn btn-danger btn-small" onclick="removeBook('${
                        book.isbn13
                      }')">
                          🗑️ Xóa
                      </button>
                  </div>
              </div>
          </div>
      `
    )
    .join('');

  container.innerHTML = `<div class="books-grid">${booksHTML}</div>`;
}

// Get status icon
function getStatusIcon(status) {
  switch (status) {
    case 'want_to_read':
      return '📋';
    case 'currently_reading':
      return '📖';
    case 'read':
      return '✅';
    default:
      return '📚';
  }
}

// Get status text
function getStatusText(status) {
  switch (status) {
    case 'want_to_read':
      return 'Muốn đọc';
    case 'currently_reading':
      return 'Đang đọc';
    case 'read':
      return 'Đã đọc';
    default:
      return 'Không xác định';
  }
}

// View book detail
function viewBookDetail(isbn13) {
  window.location.href = `/book/${isbn13}`;
}

// Edit book
function editBook(isbn13) {
  editingBook = filteredBooks.find((book) => book.isbn13 === isbn13);
  if (!editingBook) return;

  // Fill form with current values
  if (currentTab === 'bookshelf') {
    document.getElementById('editStatus').value =
      editingBook.status || 'want_to_read';
    document.getElementById('favoriteFields').style.display = 'none';
  } else {
    document.getElementById('editStatus').style.display = 'none';
    document.getElementById('favoriteFields').style.display = 'block';
    document.getElementById('editFavoriteReason').value =
      editingBook.favorite_reason || '';
  }

  document.getElementById('editRating').value =
    editingBook.personal_rating || '';
  document.getElementById('editNotes').value = editingBook.notes || '';

  document.getElementById('editBookModal').classList.add('show');
}

// Close edit modal
function closeEditModal() {
  document.getElementById('editBookModal').classList.remove('show');
  editingBook = null;
}

// Handle edit form submission
document
  .getElementById('editBookForm')
  .addEventListener('submit', async function (e) {
    e.preventDefault();

    if (!editingBook) return;

    const formData = {
      notes: document.getElementById('editNotes').value,
      personal_rating:
        parseFloat(document.getElementById('editRating').value) || null,
    };

    if (currentTab === 'bookshelf') {
      formData.status = document.getElementById('editStatus').value;
    } else {
      formData.favorite_reason =
        document.getElementById('editFavoriteReason').value;
    }

    try {
      const endpoint =
        currentTab === 'favorites'
          ? `/api/favorites/${editingBook.isbn13}`
          : `/api/bookshelf/${editingBook.isbn13}`;

      const response = await fetch(endpoint, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
        },
        body: JSON.stringify(formData),
      });

      const result = await response.json();
      if (result.success) {
        closeEditModal();
        await loadData();
        alert('Cập nhật thành công!');
      } else {
        alert('Cập nhật thất bại: ' + result.message);
      }
    } catch (error) {
      console.error('Error updating book:', error);
      alert('Có lỗi xảy ra khi cập nhật!');
    }
  });

// Remove book
async function removeBook(isbn13) {
  if (!confirm('Bạn có chắc chắn muốn xóa cuốn sách này?')) {
    return;
  }

  try {
    const endpoint =
      currentTab === 'favorites'
        ? `/api/favorites/${isbn13}`
        : `/api/bookshelf/${isbn13}`;

    const response = await fetch(endpoint, {
      method: 'DELETE',
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    const result = await response.json();
    if (result.success) {
      await loadData();
      alert('Xóa thành công!');
    } else {
      alert('Xóa thất bại: ' + result.message);
    }
  } catch (error) {
    console.error('Error removing book:', error);
    alert('Có lỗi xảy ra khi xóa!');
  }
}

// Logout function
async function logout() {
  try {
    await fetch('/api/auth/logout', {
      method: 'POST',
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });
  } catch (error) {
    console.error('Logout error:', error);
  }

  localStorage.removeItem('auth_token');
  window.location.href = '/login';
}
