// Get ISBN13 from global variable set by template
const isbn13 = window.bookISBN13;
let bookData = null;

// Load book data when page loads
document.addEventListener('DOMContentLoaded', function () {
  loadBookDetail();
});

async function loadBookDetail() {
  try {
    const response = await fetch(`/api/books/${isbn13}`);
    const data = await response.json();

    if (data.success) {
      bookData = data.book;
      displayBookDetail(bookData);
    } else {
      showError();
    }
  } catch (error) {
    console.error('Error loading book detail:', error);
    showError();
  }
}

function displayBookDetail(book) {
  // Hide loading, show book detail
  document.getElementById('loading').style.display = 'none';
  document.getElementById('bookDetail').style.display = 'block';

  // Update page title
  document.title = `📚 ${book.title} - Smart Book Recommender`;

  // Update book cover
  const bookCover = document.getElementById('bookCover');
  if (book.thumbnail) {
    bookCover.src = book.thumbnail;
    bookCover.style.display = 'block';
    bookCover.nextElementSibling.style.display = 'none';
  } else {
    bookCover.style.display = 'none';
    bookCover.nextElementSibling.style.display = 'flex';
  }

  // Update book information
  document.getElementById('bookTitle').textContent = book.title;

  const subtitle = document.getElementById('bookSubtitle');
  if (book.title_and_subtitle && book.title_and_subtitle !== book.title) {
    subtitle.textContent = book.title_and_subtitle;
    subtitle.style.display = 'block';
  } else {
    subtitle.style.display = 'none';
  }

  document.getElementById('bookAuthors').textContent =
    book.authors || 'Tác giả không xác định';

  // Update meta information
  updateBookMeta(book);

  // Update description
  const description = document.getElementById('bookDescription');
  const descriptionText =
    book.description || book.tagged_description || 'Không có mô tả.';
  const showMoreBtn = document.getElementById('showMoreBtn');

  // Check if description is longer than 500 characters
  if (descriptionText.length > 500) {
    description.dataset.fullText = descriptionText;
    description.dataset.shortText =
      descriptionText.substring(0, 500) + '...';
    description.textContent = description.dataset.shortText;
    description.classList.add('collapsed');
    showMoreBtn.style.display = 'block';
  } else {
    description.textContent = descriptionText;
    showMoreBtn.style.display = 'none';
  }

  // Update categories
  updateCategories(book);

  // Update emotion analysis
  updateEmotions(book);
}

function updateBookMeta(book) {
  const metaContainer = document.getElementById('bookMeta');
  metaContainer.innerHTML = '';

  // Rating
  if (book.average_rating) {
    const ratingDiv = createMetaItem(
      '⭐ Đánh giá',
      formatRating(book.average_rating, book.ratings_count)
    );
    metaContainer.appendChild(ratingDiv);
  }

  // ISBN
  if (book.isbn13) {
    const isbnDiv = createMetaItem('📔 ISBN', book.isbn13);
    metaContainer.appendChild(isbnDiv);
  }

  // Published Year
  if (book.published_year) {
    const yearDiv = createMetaItem(
      '📅 Năm xuất bản',
      book.published_year
    );
    metaContainer.appendChild(yearDiv);
  }

  // Pages
  if (book.num_pages) {
    const pagesDiv = createMetaItem('📄 Số trang', book.num_pages);
    metaContainer.appendChild(pagesDiv);
  }
}

function createMetaItem(label, value) {
  const div = document.createElement('div');
  div.className = 'meta-item';
  div.innerHTML = `
    <div class="meta-label">${label}</div>
    <div class="meta-value">${value}</div>
  `;
  return div;
}

function formatRating(rating, count) {
  const stars = generateStars(rating);
  const countText = count ? ` (${count} đánh giá)` : '';
  return `<div class="rating-stars">${stars} ${rating.toFixed(
    1
  )}${countText}</div>`;
}

function generateStars(rating) {
  let stars = '';
  for (let i = 1; i <= 5; i++) {
    if (i <= rating) {
      stars += '<span class="star">★</span>';
    } else {
      stars += '<span class="star empty">★</span>';
    }
  }
  return stars;
}

function updateCategories(book) {
  const categoriesContainer = document.getElementById('bookCategories');
  categoriesContainer.innerHTML = '';

  // Main categories
  if (book.categories) {
    const categories = book.categories
      .split(',')
      .map((cat) => cat.trim())
      .filter((cat) => cat);
    categories.forEach((category) => {
      const tag = document.createElement('span');
      tag.className = 'category-tag';
      tag.textContent = category;
      categoriesContainer.appendChild(tag);
    });
  }

  // Simple categories
  if (book.simple_categories) {
    const simpleCategories = book.simple_categories
      .split(',')
      .map((cat) => cat.trim())
      .filter((cat) => cat);
    simpleCategories.forEach((category) => {
      const tag = document.createElement('span');
      tag.className = 'simple-category-tag';
      tag.textContent = category;
      categoriesContainer.appendChild(tag);
    });
  }

  if (categoriesContainer.children.length === 0) {
    categoriesContainer.innerHTML =
      '<span class="category-tag">Chưa phân loại</span>';
  }
}

function updateEmotions(book) {
  const emotionsContainer = document.getElementById('emotionsGrid');
  emotionsContainer.innerHTML = '';

  if (!book.emotions) {
    document.getElementById('emotionSection').style.display = 'none';
    return;
  }

  const emotions = [
    { name: 'joy', label: 'Vui vẻ', icon: '😊' },
    { name: 'sadness', label: 'Buồn bã', icon: '😢' },
    { name: 'anger', label: 'Tức giận', icon: '😠' },
    { name: 'fear', label: 'Sợ hãi', icon: '😨' },
    { name: 'surprise', label: 'Ngạc nhiên', icon: '😲' },
    { name: 'disgust', label: 'Ghê tởm', icon: '🤢' },
    { name: 'neutral', label: 'Trung tính', icon: '😐' },
  ];

  emotions.forEach((emotion) => {
    const value = book.emotions[emotion.name];
    if (value !== null && value !== undefined) {
      const emotionDiv = document.createElement('div');
      emotionDiv.className = 'emotion-item';

      const percentage = Math.round(value * 100);
      emotionDiv.innerHTML = `
        <div class="emotion-name">${emotion.icon} ${emotion.label}</div>
        <div class="emotion-value">${percentage}%</div>
        <div class="emotion-bar">
          <div class="emotion-fill" style="width: ${percentage}%"></div>
        </div>
      `;

      emotionsContainer.appendChild(emotionDiv);
    }
  });
}

function showError() {
  document.getElementById('loading').style.display = 'none';
  document.getElementById('error').style.display = 'block';
}

// Action functions
function startChat() {
  if (bookData) {
    const query = `Chi tiết về cuốn sách "${bookData.title}" của ${bookData.authors}`;
    window.location.href = `/chat?q=${encodeURIComponent(query)}`;
  }
}

// Variables to track current status
let isFavorite = false;
let isInBookshelf = false;

// Check user authentication
async function checkAuthentication() {
  try {
    const response = await fetch('/api/auth/profile');
    return response.ok;
  } catch (error) {
    console.error('Error checking authentication:', error);
    return false;
  }
}

// Check if book is in favorites
async function checkFavoriteStatus() {
  if (!bookData) return;

  try {
    const response = await fetch(
      `/api/favorites/check/${bookData.isbn13}`
    );
    if (response.ok) {
      const data = await response.json();
      isFavorite = data.is_favorite;
      updateFavoriteButton();
    }
  } catch (error) {
    console.error('Error checking favorite status:', error);
  }
}

// Check if book is in bookshelf
async function checkBookshelfStatus() {
  if (!bookData) return;

  try {
    const response = await fetch(`/api/bookshelf/${bookData.isbn13}`);
    if (response.ok) {
      const data = await response.json();
      isInBookshelf = data.book_id ? true : false;
      updateBookshelfButton();
    } else if (response.status === 404) {
      isInBookshelf = false;
      updateBookshelfButton();
    }
  } catch (error) {
    console.error('Error checking bookshelf status:', error);
  }
}

// Update favorite button appearance
function updateFavoriteButton() {
  const btn = document.getElementById('favoriteBtn');
  const icon = document.getElementById('favoriteIcon');
  const text = document.getElementById('favoriteText');

  if (isFavorite) {
    btn.classList.remove('btn-outline');
    btn.classList.add('btn-primary');
    icon.textContent = '💖';
    text.textContent = 'Đã yêu thích';
  } else {
    btn.classList.remove('btn-primary');
    btn.classList.add('btn-outline');
    icon.textContent = '❤️';
    text.textContent = 'Yêu thích';
  }
}

// Update bookshelf button appearance
function updateBookshelfButton() {
  const btn = document.getElementById('bookshelfBtn');
  const icon = document.getElementById('bookshelfIcon');
  const text = document.getElementById('bookshelfText');

  if (isInBookshelf) {
    btn.classList.remove('btn-outline');
    btn.classList.add('btn-primary');
    icon.textContent = '📖';
    text.textContent = 'Trong tủ sách';
  } else {
    btn.classList.remove('btn-primary');
    btn.classList.add('btn-outline');
    icon.textContent = '📚';
    text.textContent = 'Thêm vào tủ sách';
  }
}

// Toggle favorite status
async function toggleFavorite() {
  if (!bookData) return;

  const isAuthenticated = await checkAuthentication();
  if (!isAuthenticated) {
    alert('Vui lòng đăng nhập để sử dụng tính năng này!');
    return;
  }

  try {
    if (isFavorite) {
      // Remove from favorites
      const response = await fetch(`/api/favorites/${bookData.isbn13}`, {
        method: 'DELETE',
      });

      if (response.ok) {
        isFavorite = false;
        updateFavoriteButton();
        showToast('Đã xóa khỏi danh sách yêu thích!', 'success');
      } else {
        showToast('Không thể xóa khỏi danh sách yêu thích!', 'error');
      }
    } else {
      // Add to favorites
      const favoriteData = {
        isbn13: bookData.isbn13,
        favorite_reason: 'Được thêm từ trang chi tiết sách',
        notes: '',
        tags: [],
      };

      const response = await fetch('/api/favorites', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(favoriteData),
      });

      if (response.ok) {
        isFavorite = true;
        updateFavoriteButton();
        showToast('Đã thêm vào danh sách yêu thích!', 'success');
      } else {
        showToast('Không thể thêm vào danh sách yêu thích!', 'error');
      }
    }
  } catch (error) {
    console.error('Error toggling favorite:', error);
    showToast('Có lỗi xảy ra!', 'error');
  }
}

// Toggle bookshelf status
async function toggleBookshelf() {
  if (!bookData) return;

  const isAuthenticated = await checkAuthentication();
  if (!isAuthenticated) {
    alert('Vui lòng đăng nhập để sử dụng tính năng này!');
    return;
  }

  try {
    if (isInBookshelf) {
      // Remove from bookshelf
      const response = await fetch(`/api/bookshelf/${bookData.isbn13}`, {
        method: 'DELETE',
      });

      if (response.ok) {
        isInBookshelf = false;
        updateBookshelfButton();
        showToast('Đã xóa khỏi tủ sách!', 'success');
      } else {
        showToast('Không thể xóa khỏi tủ sách!', 'error');
      }
    } else {
      // Add to bookshelf
      const bookshelfData = {
        isbn13: bookData.isbn13,
        status: 'want_to_read',
        notes: '',
        personal_rating: null,
      };

      const response = await fetch('/api/bookshelf', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(bookshelfData),
      });

      if (response.ok) {
        isInBookshelf = true;
        updateBookshelfButton();
        showToast('Đã thêm vào tủ sách!', 'success');
      } else {
        showToast('Không thể thêm vào tủ sách!', 'error');
      }
    }
  } catch (error) {
    console.error('Error toggling bookshelf:', error);
    showToast('Có lỗi xảy ra!', 'error');
  }
}

// Show toast notification
function showToast(message, type = 'info') {
  // Create toast element
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.style.cssText = `
    position: fixed;
    top: 20px;
    right: 20px;
    background: ${
      type === 'success'
        ? '#10b981'
        : type === 'error'
        ? '#ef4444'
        : '#3b82f6'
    };
    color: white;
    padding: 12px 24px;
    border-radius: 8px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
    z-index: 1000;
    opacity: 0;
    transform: translateX(100%);
    transition: all 0.3s ease;
  `;
  toast.textContent = message;

  document.body.appendChild(toast);

  // Animate in
  setTimeout(() => {
    toast.style.opacity = '1';
    toast.style.transform = 'translateX(0)';
  }, 100);

  // Remove after 3 seconds
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    setTimeout(() => {
      if (toast.parentNode) {
        toast.parentNode.removeChild(toast);
      }
    }, 300);
  }, 3000);
}

function shareBook() {
  if (navigator.share && bookData) {
    navigator.share({
      title: bookData.title,
      text: `Khám phá cuốn sách "${bookData.title}" của ${bookData.authors}`,
      url: window.location.href,
    });
  } else {
    // Fallback: copy to clipboard
    navigator.clipboard.writeText(window.location.href).then(() => {
      alert('Đã sao chép liên kết sách vào clipboard!');
    });
  }
}

function toggleDescription() {
  const description = document.getElementById('bookDescription');
  const showMoreBtn = document.getElementById('showMoreBtn');
  const isCollapsed = description.classList.contains('collapsed');

  if (isCollapsed) {
    // Show full text
    description.textContent = description.dataset.fullText;
    description.classList.remove('collapsed');
    showMoreBtn.textContent = 'Thu gọn';
  } else {
    // Show short text
    description.textContent = description.dataset.shortText;
    description.classList.add('collapsed');
    showMoreBtn.textContent = 'Hiển thị thêm';
  }
}
