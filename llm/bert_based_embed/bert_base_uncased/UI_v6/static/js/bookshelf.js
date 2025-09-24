let currentFilter = 'all';
let books = [];
let filteredBooks = [];
let currentEditRating = 0;

// Load bookshelf when page loads
document.addEventListener('DOMContentLoaded', function () {
  loadBookshelf();
  setupEventListeners();
});

function setupEventListeners() {
  // Status tab listeners
  document.querySelectorAll('.status-tab').forEach((tab) => {
    tab.addEventListener('click', function () {
      // Remove active class from all tabs
      document
        .querySelectorAll('.status-tab')
        .forEach((t) => t.classList.remove('active'));
      // Add active class to clicked tab
      this.classList.add('active');

      currentFilter = this.dataset.status;
      filterBooks();
    });
  });

  // Search input listener
  document
    .getElementById('searchInput')
    .addEventListener('input', function () {
      filterBooks();
    });

  // Sort select listener
  document
    .getElementById('sortSelect')
    .addEventListener('change', function () {
      sortBooks();
    });

  // Star rating listeners
  document.querySelectorAll('#editRating .star').forEach((star) => {
    star.addEventListener('click', function () {
      const rating = parseInt(this.dataset.rating);
      setRating(rating);
    });
  });

  // Edit form submit
  document
    .getElementById('editForm')
    .addEventListener('submit', function (e) {
      e.preventDefault();
      saveBookEdits();
    });
}

async function loadBookshelf() {
  try {
    // Load bookshelf stats
    const statsResponse = await fetch('/api/bookshelf/stats');
    const statsData = await statsResponse.json();

    if (statsData.success) {
      updateStats(statsData.stats);
    }

    // Load bookshelf books
    const response = await fetch('/api/bookshelf?limit=100');
    const data = await response.json();

    if (data.success) {
      books = data.books;
      filteredBooks = [...books];
      renderBooks();
      updateTabCounts();
    } else {
      showError(
        'Không thể tải kệ sách: ' + (data.message || 'Lỗi không xác định')
      );
    }
  } catch (error) {
    console.error('Error loading bookshelf:', error);
    showError('Có lỗi xảy ra khi tải kệ sách');
  }
}

function updateStats(stats) {
  document.getElementById('totalBooks').textContent = stats.total || 0;
  document.getElementById('readBooks').textContent = stats.read || 0;
  document.getElementById('readingBooks').textContent =
    stats.currently_reading || 0;
  document.getElementById('wantToReadBooks').textContent =
    stats.want_to_read || 0;
}

function updateTabCounts() {
  const allCount = books.length;
  const wantToReadCount = books.filter(
    (book) => book.status === 'want_to_read'
  ).length;
  const currentlyReadingCount = books.filter(
    (book) => book.status === 'currently_reading'
  ).length;
  const readCount = books.filter((book) => book.status === 'read').length;

  document.getElementById('allCount').textContent = allCount;
  document.getElementById('wantToReadCount').textContent =
    wantToReadCount;
  document.getElementById('currentlyReadingCount').textContent =
    currentlyReadingCount;
  document.getElementById('readCount').textContent = readCount;
}

function filterBooks() {
  const searchTerm = document
    .getElementById('searchInput')
    .value.toLowerCase()
    .trim();

  filteredBooks = books.filter((book) => {
    // Filter by status
    const statusMatch =
      currentFilter === 'all' || book.status === currentFilter;

    // Filter by search term
    const searchMatch =
      !searchTerm ||
      book.title.toLowerCase().includes(searchTerm) ||
      book.authors.toLowerCase().includes(searchTerm);

    return statusMatch && searchMatch;
  });

  sortBooks();
}

function sortBooks() {
  const sortBy = document.getElementById('sortSelect').value;

  filteredBooks.sort((a, b) => {
    switch (sortBy) {
      case 'added_desc':
        return new Date(b.added_at) - new Date(a.added_at);
      case 'added_asc':
        return new Date(a.added_at) - new Date(b.added_at);
      case 'title_asc':
        return a.title.localeCompare(b.title);
      case 'title_desc':
        return b.title.localeCompare(a.title);
      case 'rating_desc':
        return (b.personal_rating || 0) - (a.personal_rating || 0);
      default:
        return 0;
    }
  });

  renderBooks();
}

function renderBooks() {
  const container = document.getElementById('booksContainer');
  const emptyState = document.getElementById('emptyState');

  if (filteredBooks.length === 0) {
    container.style.display = 'none';
    emptyState.style.display = 'block';
    return;
  }

  container.style.display = 'block';
  emptyState.style.display = 'none';

  const booksGrid = `
          <div class="books-grid">
              ${filteredBooks
                .map((book) => createBookCard(book))
                .join('')}
          </div>
      `;

  container.innerHTML = booksGrid;
}

function createBookCard(book) {
  const statusLabels = {
    want_to_read: 'Muốn đọc',
    currently_reading: 'Đang đọc',
    read: 'Đã đọc',
  };

  const progress = book.progress || 0;
  const rating =
    '★'.repeat(book.personal_rating || 0) +
    '☆'.repeat(5 - (book.personal_rating || 0));

  return `
          <div class="book-card">
              <div class="book-thumbnail">
                  <img src="${
                    book.thumbnail || '/static/images/no-cover.jpg'
                  }" alt="${book.title}" loading="lazy">
                  <div class="book-status-badge status-${book.status}">
                      ${statusLabels[book.status]}
                  </div>
              </div>
              <div class="book-info">
                  <h3 class="book-title">${book.title}</h3>
                  <p class="book-author">${book.authors}</p>
                  
                  <div class="book-meta">
                      <span>Thêm: ${formatDate(book.added_at)}</span>
                      ${
                        book.personal_rating
                          ? `<span>${rating}</span>`
                          : ''
                      }
                  </div>
                  
                  ${
                    book.status === 'currently_reading'
                      ? `
                      <div class="reading-progress">
                          <div class="progress-bar" style="width: ${progress}%"></div>
                      </div>
                      <div style="font-size: 0.8rem; color: var(--text-light); margin-bottom: 0.5rem;">
                          Tiến độ: ${progress}%
                      </div>
                  `
                      : ''
                  }
                  
                  <div class="book-actions">
                      <button class="btn btn-small btn-primary" onclick="editBook('${
                        book.isbn13
                      }')">
                          ✏️ Chỉnh sửa
                      </button>
                      <button class="btn btn-small btn-secondary" onclick="viewBook('${
                        book.isbn13
                      }')">
                          👁️ Xem
                      </button>
                      <button class="btn btn-small btn-secondary" onclick="removeBook('${
                        book.isbn13
                      }')">
                          🗑️ Xóa
                      </button>
                  </div>
              </div>
          </div>
      `;
}

function formatDate(dateString) {
  if (!dateString) return '';
  const date = new Date(dateString);
  return date.toLocaleDateString('vi-VN');
}

function editBook(isbn13) {
  const book = books.find((b) => b.isbn13 === isbn13);
  if (!book) return;

  // Populate form
  document.getElementById('editIsbn').value = isbn13;
  document.getElementById('editStatus').value = book.status;
  document.getElementById('editProgress').value = book.progress || 0;
  document.getElementById('editNotes').value = book.notes || '';
  document.getElementById('editDateStarted').value = book.date_started
    ? book.date_started.split('T')[0]
    : '';
  document.getElementById('editDateFinished').value = book.date_finished
    ? book.date_finished.split('T')[0]
    : '';

  setRating(book.personal_rating || 0);

  // Show modal
  document.getElementById('editModal').style.display = 'block';
}

function setRating(rating) {
  currentEditRating = rating;
  document
    .querySelectorAll('#editRating .star')
    .forEach((star, index) => {
      star.classList.toggle('active', index < rating);
    });
}

async function saveBookEdits() {
  const isbn13 = document.getElementById('editIsbn').value;
  const formData = {
    status: document.getElementById('editStatus').value,
    progress:
      parseInt(document.getElementById('editProgress').value) || 0,
    notes: document.getElementById('editNotes').value,
    personal_rating: currentEditRating || null,
    date_started:
      document.getElementById('editDateStarted').value || null,
    date_finished:
      document.getElementById('editDateFinished').value || null,
  };

  try {
    const response = await fetch(`/api/bookshelf/${isbn13}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(formData),
    });

    const data = await response.json();

    if (data.success) {
      closeEditModal();
      loadBookshelf(); // Reload to get updated data
      showSuccess('Đã cập nhật thông tin sách thành công!');
    } else {
      showError(
        'Không thể cập nhật: ' + (data.message || 'Lỗi không xác định')
      );
    }
  } catch (error) {
    console.error('Error updating book:', error);
    showError('Có lỗi xảy ra khi cập nhật sách');
  }
}

function closeEditModal() {
  document.getElementById('editModal').style.display = 'none';
  currentEditRating = 0;
}

function viewBook(isbn13) {
  window.open(`/book/${isbn13}`, '_blank');
}

async function removeBook(isbn13) {
  if (!confirm('Bạn có chắc chắn muốn xóa sách này khỏi kệ sách?')) {
    return;
  }

  try {
    const response = await fetch(`/api/bookshelf/${isbn13}`, {
      method: 'DELETE',
    });

    const data = await response.json();

    if (data.success) {
      loadBookshelf(); // Reload bookshelf
      showSuccess('Đã xóa sách khỏi kệ sách!');
    } else {
      showError(
        'Không thể xóa sách: ' + (data.message || 'Lỗi không xác định')
      );
    }
  } catch (error) {
    console.error('Error removing book:', error);
    showError('Có lỗi xảy ra khi xóa sách');
  }
}

function showSuccess(message) {
  // You can implement a toast notification here
  alert(message);
}

function showError(message) {
  // You can implement a toast notification here
  alert(message);
}

// Close modal when clicking outside
window.onclick = function (event) {
  const modal = document.getElementById('editModal');
  if (event.target === modal) {
    closeEditModal();
  }
};
