let currentPage = 1;
let totalPages = 1;
let categorySlug = '';
let isLoading = false;

// Category icons and descriptions
const categoryData = {
    'khoa-hoc-vien-tuong': { icon: '🔬', description: 'Khám phá thế giới khoa học và viễn tưởng đầy màu sắc' },
    'van-hoc': { icon: '📖', description: 'Những tác phẩm văn học kinh điển và hiện đại' },
    'lich-su': { icon: '📜', description: 'Tìm hiểu về quá khứ để hiểu rõ hiện tại' },
    'kinh-te': { icon: '💰', description: 'Kiến thức về kinh tế và tài chính' },
    'tam-ly': { icon: '🧠', description: 'Hiểu biết về tâm lý con người' },
    'trinh-tham': { icon: '🔍', description: 'Những câu chuyện ly kỳ và bí ẩn' },
    'the-thao': { icon: '⚽', description: 'Thế giới thể thao đầy sôi động' },
    'du-lich': { icon: '✈️', description: 'Khám phá thế giới qua những cuốn sách' },
    'nau-an': { icon: '🍳', description: 'Nghệ thuật ẩm thực và công thức nấu ăn' },
    'giao-duc': { icon: '🎓', description: 'Kiến thức giáo dục và học tập' },
    'kinh-doanh': { icon: '💼', description: 'Chiến lược kinh doanh và quản lý' },
    'cong-nghe': { icon: '💻', description: 'Công nghệ và đổi mới sáng tạo' },
    'suc-khoe': { icon: '❤️', description: 'Chăm sóc sức khỏe và lối sống' },
    'gia-dinh': { icon: '👨‍👩‍👧‍👦', description: 'Hạnh phúc gia đình và nuôi dạy con' },
    'thieu-nhi': { icon: '🧸', description: 'Sách dành cho trẻ em và thiếu niên' }
};

function updateCategoryDisplay() {
    const data = categoryData[categorySlug] || { icon: '📚', description: 'Khám phá những cuốn sách hay trong thể loại này' };
    document.getElementById('categoryIcon').textContent = data.icon;
    document.getElementById('categoryDescription').textContent = data.description;
}

function generateStars(rating) {
    const fullStars = Math.floor(rating);
    const hasHalfStar = rating % 1 !== 0;
    let stars = '';

    for (let i = 0; i < fullStars; i++) {
        stars += '<span class="star">★</span>';
    }

    if (hasHalfStar) {
        stars += '<span class="star">☆</span>';
    }

    for (let i = fullStars + (hasHalfStar ? 1 : 0); i < 5; i++) {
        stars += '<span class="star" style="color: #ddd;">☆</span>';
    }

    return stars;
}

function renderBooks(books, totalBooks, currentPage, totalPages) {
    const container = document.getElementById('booksContainer');
    const statsBar = document.getElementById('statsBar');
    const statsText = document.getElementById('statsText');
    const paginationContainer = document.getElementById('paginationContainer');

    if (books.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📚</div>
                <h3>Không tìm thấy sách nào</h3>
                <p>Thử thay đổi bộ lọc hoặc từ khóa tìm kiếm</p>
            </div>
        `;
        statsBar.style.display = 'none';
        paginationContainer.style.display = 'none';
        return;
    }

    const booksHTML = books.map(book => `
        <div class="book-card" onclick="viewBookDetails('${book.id}')">
            <div class="book-cover">
                ${book.image_url ? `<img src="${book.image_url}" alt="${book.title}" onerror="this.style.display='none'">` : '📖'}
            </div>
            <div class="book-title">${book.title}</div>
            <div class="book-author">${book.author || 'Tác giả không rõ'}</div>
            <div class="book-rating">
                <div class="stars">${generateStars(book.average_rating || 0)}</div>
                <span class="rating-text">(${book.average_rating ? book.average_rating.toFixed(1) : 'N/A'})</span>
            </div>
            <div class="book-actions">
                <button class="btn btn-primary" onclick="event.stopPropagation(); getRecommendations('${book.id}')">
                    Gợi ý tương tự
                </button>
                ${window.userLoggedIn ? `<button class="btn btn-secondary" onclick="event.stopPropagation(); toggleFavorite('${book.id}')">♡</button>` : ''}
            </div>
        </div>
    `).join('');

    container.innerHTML = `<div class="books-grid">${booksHTML}</div>`;

    // Update stats
    const startItem = (currentPage - 1) * 12 + 1;
    const endItem = Math.min(currentPage * 12, totalBooks);
    statsText.textContent = `Hiển thị ${startItem}-${endItem} trong tổng số ${totalBooks} cuốn sách`;
    document.getElementById('pageInfo').textContent = `Trang ${currentPage} / ${totalPages}`;
    statsBar.style.display = 'flex';

    // Update pagination
    updatePagination(currentPage, totalPages);
    paginationContainer.style.display = totalPages > 1 ? 'flex' : 'none';
}

function updatePagination(current, total) {
    const prevButton = document.getElementById('prevButton');
    const nextButton = document.getElementById('nextButton');
    const pageInfo = document.querySelector('#paginationContainer #pageInfo');

    prevButton.disabled = current <= 1;
    nextButton.disabled = current >= total;
    pageInfo.textContent = `${current} / ${total}`;

    prevButton.onclick = () => {
        if (current > 1) {
            currentPage = current - 1;
            loadBooks();
        }
    };

    nextButton.onclick = () => {
        if (current < total) {
            currentPage = current + 1;
            loadBooks();
        }
    };
}

async function loadBooks() {
    if (isLoading) return;
    isLoading = true;

    try {
        const searchTerm = document.getElementById('bookSearch').value;
        const sortBy = document.getElementById('sortSelect').value;
        const minRating = document.getElementById('ratingFilter').value;

        const params = new URLSearchParams({
            page: currentPage,
            limit: 12,
            sort: sortBy
        });

        if (searchTerm) params.append('search', searchTerm);
        if (minRating) params.append('min_rating', minRating);

        const response = await fetch(`/api/categories/${categorySlug}/books?${params}`);
        const data = await response.json();

        if (data.success) {
            totalPages = data.total_pages;
            renderBooks(data.books, data.total_books, data.current_page, data.total_pages);
        } else {
            throw new Error(data.message || 'Không thể tải sách');
        }
    } catch (error) {
        console.error('Error loading books:', error);
        document.getElementById('booksContainer').innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">❌</div>
                <h3>Có lỗi xảy ra</h3>
                <p>Không thể tải danh sách sách. Vui lòng thử lại sau.</p>
            </div>
        `;
    } finally {
        isLoading = false;
    }
}

function viewBookDetails(bookId) {
    // Navigate to book details page (implement as needed)
    console.log('View book details:', bookId);
}

function getRecommendations(bookId) {
    // Navigate to recommendations page (implement as needed)
    console.log('Get recommendations for:', bookId);
}

function toggleFavorite(bookId) {
    // Toggle favorite status (implement as needed)
    console.log('Toggle favorite:', bookId);
}

// Event listeners
document.getElementById('bookSearch').addEventListener('input', debounce(() => {
    currentPage = 1;
    loadBooks();
}, 500));

document.getElementById('sortSelect').addEventListener('change', () => {
    currentPage = 1;
    loadBooks();
});

document.getElementById('ratingFilter').addEventListener('change', () => {
    currentPage = 1;
    loadBooks();
});

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Initialize page
document.addEventListener('DOMContentLoaded', () => {
    // Get dynamic data from window variables
    categorySlug = window.categorySlug || '';
    
    updateCategoryDisplay();
    loadBooks();
});
