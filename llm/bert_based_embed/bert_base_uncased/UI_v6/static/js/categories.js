let allCategories = [];

// Category icons mapping
const categoryIcons = {
  'khoa-hoc-vien-tuong': '🔬',
  'van-hoc': '📖',
  'lich-su': '📜',
  'kinh-te': '💰',
  'tam-ly': '🧠',
  'trinh-tham': '🔍',
  'the-thao': '⚽',
  'du-lich': '✈️',
  'nau-an': '🍳',
  'giao-duc': '🎓',
  'kinh-doanh': '💼',
  'cong-nghe': '💻',
  'suc-khoe': '❤️',
  'gia-dinh': '👨‍👩‍👧‍👦',
  'thieu-nhi': '🧸',
  default: '📚',
};

const categoryDescriptions = {
  'khoa-hoc-vien-tuong':
    'Khám phá thế giới khoa học và viễn tưởng đầy màu sắc',
  'van-hoc': 'Những tác phẩm văn học kinh điển và hiện đại',
  'lich-su': 'Tìm hiểu về quá khứ để hiểu rõ hiện tại',
  'kinh-te': 'Kiến thức về kinh tế và tài chính',
  'tam-ly': 'Hiểu biết về tâm lý con người',
  'trinh-tham': 'Những câu chuyện ly kỳ và bí ẩn',
  'the-thao': 'Thế giới thể thao đầy sôi động',
  'du-lich': 'Khám phá thế giới qua những cuốn sách',
  'nau-an': 'Nghệ thuật ẩm thực và công thức nấu ăn',
  'giao-duc': 'Kiến thức giáo dục và học tập',
  'kinh-doanh': 'Chiến lược kinh doanh và quản lý',
  'cong-nghe': 'Công nghệ và đổi mới sáng tạo',
  'suc-khoe': 'Chăm sóc sức khỏe và lối sống',
  'gia-dinh': 'Hạnh phúc gia đình và nuôi dạy con',
  'thieu-nhi': 'Sách dành cho trẻ em và thiếu niên',
};

function formatCategoryName(slug) {
  return slug.replace(/-/g, ' ').replace(/\b\w/g, (l) => l.toUpperCase());
}

function getCategoryIcon(slug) {
  return categoryIcons[slug] || categoryIcons['default'];
}

function getCategoryDescription(slug) {
  return (
    categoryDescriptions[slug] ||
    'Khám phá những cuốn sách thú vị trong thể loại này'
  );
}

function renderCategories(categories) {
  const container = document.getElementById('categoriesContainer');

  if (categories.length === 0) {
    container.innerHTML = `
              <div class="empty-state">
                  <div class="empty-icon">📚</div>
                  <h3>Không tìm thấy thể loại nào</h3>
                  <p>Thử tìm kiếm với từ khóa khác</p>
              </div>
          `;
    return;
  }

  const categoriesHTML = categories
    .map(
      (category) => `
          <a href="/category/${category.slug}" class="category-card">
              <div class="category-icon">${getCategoryIcon(
                category.slug
              )}</div>
              <div class="category-name">${formatCategoryName(
                category.name
              )}</div>
              <div class="category-count">${
                category.count
              } cuốn sách</div>
              <div class="category-description">${getCategoryDescription(
                category.slug
              )}</div>
          </a>
      `
    )
    .join('');

  container.innerHTML = `<div class="categories-grid">${categoriesHTML}</div>`;
}

function filterCategories(searchTerm) {
  const filtered = allCategories.filter(
    (category) =>
      formatCategoryName(category.name)
        .toLowerCase()
        .includes(searchTerm.toLowerCase()) ||
      getCategoryDescription(category.slug)
        .toLowerCase()
        .includes(searchTerm.toLowerCase())
  );
  renderCategories(filtered);
}

async function loadCategories() {
  try {
    const response = await fetch('/api/categories');
    const data = await response.json();

    if (data.success) {
      allCategories = data.categories;
      renderCategories(allCategories);
    } else {
      throw new Error(data.message || 'Không thể tải danh sách thể loại');
    }
  } catch (error) {
    console.error('Error loading categories:', error);
    document.getElementById('categoriesContainer').innerHTML = `
              <div class="empty-state">
                  <div class="empty-icon">❌</div>
                  <h3>Có lỗi xảy ra</h3>
                  <p>Không thể tải danh sách thể loại. Vui lòng thử lại sau.</p>
              </div>
          `;
  }
}

// Search functionality
document
  .getElementById('categorySearch')
  .addEventListener('input', (e) => {
    filterCategories(e.target.value);
  });

// Load categories on page load
document.addEventListener('DOMContentLoaded', loadCategories);
