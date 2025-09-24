let currentUser = null;
let favorites = [];
let filteredFavorites = [];
let allTags = [];
let selectedTags = [];
let editingFavorite = null;
let editingTags = [];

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
      await loadFavorites();
    } else {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
  } catch (error) {
    console.error('Auth check failed:', error);
    window.location.href = '/login';
  }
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
      extractTags();
      updateStats();
      applyFilters();
    } else {
      throw new Error('Failed to load favorites');
    }
  } catch (error) {
    console.error('Failed to load favorites:', error);
    displayError('Không thể tải danh sách sách yêu thích');
  }
}

// Extract all tags from favorites
function extractTags() {
  const tagSet = new Set();
  favorites.forEach((book) => {
    if (book.tags && Array.isArray(book.tags)) {
      book.tags.forEach((tag) => tagSet.add(tag));
    }
  });
  allTags = Array.from(tagSet);
  displayTagFilter();
}

// Display tag filter
function displayTagFilter() {
  if (allTags.length === 0) {
    document.getElementById('tagFilter').style.display = 'none';
    return;
  }

  document.getElementById('tagFilter').style.display = 'block';
  const container = document.getElementById('tagsContainer');

  // Add "All" tag
  let tagsHTML = `<span class="tag ${
    selectedTags.length === 0 ? 'active' : ''
  }" 
                              onclick="selectTag('')">Tất cả</span>`;

  // Add individual tags
  tagsHTML += allTags
    .map(
      (tag) =>
        `<span class="tag ${selectedTags.includes(tag) ? 'active' : ''}" 
                  onclick="selectTag('${tag}')">${tag}</span>`
    )
    .join('');

  container.innerHTML = tagsHTML;
}

// Select tag for filtering
function selectTag(tag) {
  if (tag === '') {
    selectedTags = [];
  } else {
    const index = selectedTags.indexOf(tag);
    if (index > -1) {
      selectedTags.splice(index, 1);
    } else {
      selectedTags.push(tag);
    }
  }
  displayTagFilter();
  applyFilters();
}

// Update statistics
function updateStats() {
  document.getElementById('totalFavorites').textContent =
    favorites.length;
  document.getElementById('totalTags').textContent = allTags.length;
}

// Apply filters
function applyFilters() {
  const searchTerm = document
    .getElementById('searchInput')
    .value.toLowerCase();
  const sortBy = document.getElementById('sortBy').value;

  let filtered = [...favorites];

  // Filter by tags
  if (selectedTags.length > 0) {
    filtered = filtered.filter((book) => {
      if (!book.tags || !Array.isArray(book.tags)) return false;
      return selectedTags.some((tag) => book.tags.includes(tag));
    });
  }

  // Search filter
  if (searchTerm) {
    filtered = filtered.filter(
      (book) =>
        book.title.toLowerCase().includes(searchTerm) ||
        book.authors.toLowerCase().includes(searchTerm) ||
        (book.favorite_reason &&
          book.favorite_reason.toLowerCase().includes(searchTerm)) ||
        (book.notes && book.notes.toLowerCase().includes(searchTerm))
    );
  }

  // Sort books
  filtered.sort((a, b) => {
    switch (sortBy) {
      case 'title':
        return a.title.localeCompare(b.title);
      case 'authors':
        return a.authors.localeCompare(b.authors);
      default: // created_at
        return new Date(b.created_at) - new Date(a.created_at);
    }
  });

  filteredFavorites = filtered;
  displayBooks();
}

// Search books
function searchBooks() {
  applyFilters();
}

// Display books
function displayBooks() {
  const container = document.getElementById('booksContainer');

  if (filteredFavorites.length === 0) {
    container.innerHTML = `
              <div class="empty-state">
                  <div class="empty-icon">💔</div>
                  <h3>Chưa có sách yêu thích nào</h3>
                  <p>Hãy tìm và thêm những cuốn sách bạn yêu thích vào danh sách này!</p>
                  <a href="/" class="btn btn-favorite" style="margin-top: 1rem;">
                      🔍 Khám phá sách
                  </a>
              </div>
          `;
    return;
  }

  const booksHTML = filteredFavorites
    .map(
      (book) => `
          <div class="book-card">
              <img src="${book.thumbnail || '/cover-not-found.jpg'}" 
                    alt="${book.title}" class="book-cover" 
                    onerror="this.src='/cover-not-found.jpg'">
              <div class="book-info">
                  <h3 class="book-title">${book.title}</h3>
                  <p class="book-authors">✍️ ${book.authors}</p>
                  
                  <div class="favorite-date">
                      <span>📅 Yêu thích từ: ${formatDate(
                        book.created_at
                      )}</span>
                  </div>
                  
                  ${
                    book.favorite_reason
                      ? `
                      <div class="favorite-reason">
                          "💭 ${book.favorite_reason}"
                      </div>
                  `
                      : ''
                  }
                  
                  ${
                    book.tags && book.tags.length > 0
                      ? `
                      <div class="book-tags">
                          ${book.tags
                            .map(
                              (tag) =>
                                `<span class="book-tag">${tag}</span>`
                            )
                            .join('')}
                      </div>
                  `
                      : ''
                  }
                  
                  ${
                    book.notes
                      ? `
                      <p class="book-notes">📝 ${book.notes}</p>
                  `
                      : ''
                  }
                  
                  <div class="book-actions">
                      <button class="btn btn-primary btn-small" onclick="viewBookDetail('${
                        book.isbn13
                      }')">
                          👁️ Xem chi tiết
                      </button>
                      <button class="btn btn-favorite btn-small" onclick="editFavorite('${
                        book.isbn13
                      }')">
                          ✏️ Chỉnh sửa
                      </button>
                      <button class="btn btn-danger btn-small" onclick="removeFavorite('${
                        book.isbn13
                      }')">
                          💔 Bỏ yêu thích
                      </button>
                  </div>
              </div>
          </div>
      `
    )
    .join('');

  container.innerHTML = `<div class="books-grid">${booksHTML}</div>`;
}

// Format date
function formatDate(dateString) {
  const date = new Date(dateString);
  return date.toLocaleDateString('vi-VN');
}

// Display error
function displayError(message) {
  document.getElementById('booksContainer').innerHTML = `
          <div class="empty-state">
              <div class="empty-icon">❌</div>
              <h3>Có lỗi xảy ra</h3>
              <p>${message}</p>
              <button class="btn btn-primary" onclick="loadFavorites()">
                  🔄 Thử lại
              </button>
          </div>
      `;
}

// View book detail
function viewBookDetail(isbn13) {
  window.location.href = `/book/${isbn13}`;
}

// Edit favorite
function editFavorite(isbn13) {
  editingFavorite = favorites.find((book) => book.isbn13 === isbn13);
  if (!editingFavorite) return;

  // Fill form with current values
  document.getElementById('editFavoriteReason').value =
    editingFavorite.favorite_reason || '';
  document.getElementById('editNotes').value =
    editingFavorite.notes || '';

  // Set up tags
  editingTags = editingFavorite.tags ? [...editingFavorite.tags] : [];
  updateTagInputDisplay();

  document.getElementById('editFavoriteModal').classList.add('show');
}

// Update tag input display
function updateTagInputDisplay() {
  const container = document.getElementById('tagInputContainer');
  const input = document.getElementById('tagInput');

  // Clear and rebuild
  container.innerHTML = '';

  // Add existing tags
  editingTags.forEach((tag, index) => {
    const tagElement = document.createElement('span');
    tagElement.className = 'tag-input-item';
    tagElement.innerHTML = `
              ${tag}
              <span class="tag-remove" onclick="removeEditingTag(${index})">×</span>
          `;
    container.appendChild(tagElement);
  });

  // Re-add input field
  const newInput = document.createElement('input');
  newInput.type = 'text';
  newInput.id = 'tagInput';
  newInput.className = 'tag-input-field';
  newInput.placeholder = 'Thêm nhãn...';
  newInput.onkeypress = handleTagInput;
  container.appendChild(newInput);
}

// Handle tag input
function handleTagInput(event) {
  if (event.key === 'Enter') {
    event.preventDefault();
    const input = event.target;
    const value = input.value.trim();

    if (value && !editingTags.includes(value)) {
      editingTags.push(value);
      input.value = '';
      updateTagInputDisplay();
    }
  }
}

// Remove editing tag
function removeEditingTag(index) {
  editingTags.splice(index, 1);
  updateTagInputDisplay();
}

// Close edit modal
function closeEditModal() {
  document.getElementById('editFavoriteModal').classList.remove('show');
  editingFavorite = null;
  editingTags = [];
}

// Handle edit form submission
document
  .getElementById('editFavoriteForm')
  .addEventListener('submit', async function (e) {
    e.preventDefault();

    if (!editingFavorite) return;

    const formData = {
      favorite_reason:
        document.getElementById('editFavoriteReason').value,
      notes: document.getElementById('editNotes').value,
      tags: editingTags,
    };

    try {
      const response = await fetch(
        `/api/favorites/${editingFavorite.isbn13}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
          },
          body: JSON.stringify(formData),
        }
      );

      const result = await response.json();
      if (result.success) {
        closeEditModal();
        await loadFavorites();
        alert('Cập nhật thành công! 💖');
      } else {
        alert('Cập nhật thất bại: ' + result.message);
      }
    } catch (error) {
      console.error('Error updating favorite:', error);
      alert('Có lỗi xảy ra khi cập nhật!');
    }
  });

// Remove from favorites
async function removeFavorite(isbn13) {
  if (!confirm('Bạn có chắc chắn muốn bỏ yêu thích cuốn sách này? 💔')) {
    return;
  }

  try {
    const response = await fetch(`/api/favorites/${isbn13}`, {
      method: 'DELETE',
      headers: {
        Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
      },
    });

    const result = await response.json();
    if (result.success) {
      await loadFavorites();
      alert('Đã bỏ yêu thích thành công! 💔');
    } else {
      alert('Xóa thất bại: ' + result.message);
    }
  } catch (error) {
    console.error('Error removing favorite:', error);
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
