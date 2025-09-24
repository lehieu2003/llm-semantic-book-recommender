let currentPage = 1;
      let totalPages = 1;
      let currentPeriod = 'all';
      let isLoading = false;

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

      function formatNumber(num) {
          if (num >= 1000000) {
              return (num / 1000000).toFixed(1) + 'M';
          } else if (num >= 1000) {
              return (num / 1000).toFixed(1) + 'K';
          }
          return num.toString();
      }

      function renderBestsellers(books, totalBooks, currentPage, totalPages) {
          const container = document.getElementById('bestsellersContainer');
          const statsBar = document.getElementById('statsBar');
          const statsText = document.getElementById('statsText');
          const periodInfo = document.getElementById('periodInfo');
          const paginationContainer = document.getElementById('paginationContainer');

          if (books.length === 0) {
              container.innerHTML = `
                  <div class="empty-state">
                      <div class="empty-icon">📚</div>
                      <h3>Không tìm thấy bestseller nào</h3>
                      <p>Thử thay đổi bộ lọc hoặc khoảng thời gian</p>
                  </div>
              `;
              statsBar.style.display = 'none';
              paginationContainer.style.display = 'none';
              return;
          }

          const bestsellersHTML = books.map((book, index) => {
              const rank = (currentPage - 1) * 12 + index + 1;
              return `
                  <div class="bestseller-card" onclick="viewBookDetails('${book.id}')">
                      <div class="rank-badge">#${rank}</div>
                      <div class="book-cover">
                          ${book.image_url ? `<img src="${book.image_url}" alt="${book.title}" onerror="this.style.display='none'">` : '📖'}
                      </div>
                      <div class="book-title">${book.title}</div>
                      <div class="book-author">${book.author || 'Tác giả không rõ'}</div>

                      <div class="book-stats">
                          <div class="stat-item">
                              <span class="stat-value">${formatNumber(book.views || 0)}</span>
                              <span class="stat-label">Lượt xem</span>
                          </div>
                          <div class="stat-item">
                              <span class="stat-value">${formatNumber(book.likes || 0)}</span>
                              <span class="stat-label">Lượt thích</span>
                          </div>
                          <div class="stat-item">
                              <span class="stat-value">${book.reviews_count || 0}</span>
                              <span class="stat-label">Đánh giá</span>
                          </div>
                      </div>

                      <div class="book-rating">
                          <div class="stars">${generateStars(book.average_rating || 0)}</div>
                          <span class="rating-text">${book.average_rating ? book.average_rating.toFixed(1) : 'N/A'}</span>
                      </div>

                      <div class="book-actions">
                          <button class="btn btn-primary" onclick="event.stopPropagation(); getRecommendations('${book.id}')">
                              Gợi ý tương tự
                          </button>
                          ${window.userLoggedIn ? `<button class="btn btn-secondary" onclick="event.stopPropagation(); toggleFavorite('${book.id}')">♡</button>` : ''}
                      </div>
                  </div>
              `;
          }).join('');

          container.innerHTML = `<div class="bestsellers-grid">${bestsellersHTML}</div>`;

          // Update stats
          const startItem = (currentPage - 1) * 12 + 1;
          const endItem = Math.min(currentPage * 12, totalBooks);
          statsText.textContent = `Hiển thị ${startItem}-${endItem} trong tổng số ${totalBooks} bestsellers`;

          const periodLabels = {
              'all': 'Tất cả thời gian',
              'year': 'Năm nay',
              'month': 'Tháng này',
              'week': 'Tuần này'
          };
          periodInfo.textContent = `Khoảng thời gian: ${periodLabels[currentPeriod]}`;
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
                  loadBestsellers();
              }
          };

          nextButton.onclick = () => {
              if (current < total) {
                  currentPage = current + 1;
                  loadBestsellers();
              }
          };
      }

      async function loadBestsellers() {
          if (isLoading) return;
          isLoading = true;

          try {
              const searchTerm = document.getElementById('bookSearch').value;
              const sortBy = document.getElementById('sortSelect').value;
              const categoryFilter = document.getElementById('categoryFilter').value;

              const params = new URLSearchParams({
                  page: currentPage,
                  limit: 12,
                  period: currentPeriod,
                  sort: sortBy
              });

              if (searchTerm) params.append('search', searchTerm);
              if (categoryFilter) params.append('category', categoryFilter);

              const response = await fetch(`/api/bestsellers/all?${params}`);
              const data = await response.json();

              if (data.success) {
                  totalPages = data.total_pages;
                  renderBestsellers(data.books, data.total_books, data.current_page, data.total_pages);
              } else {
                  throw new Error(data.message || 'Không thể tải bestsellers');
              }
          } catch (error) {
              console.error('Error loading bestsellers:', error);
              document.getElementById('bestsellersContainer').innerHTML = `
                  <div class="empty-state">
                      <div class="empty-icon">❌</div>
                      <h3>Có lỗi xảy ra</h3>
                      <p>Không thể tải danh sách bestsellers. Vui lòng thử lại sau.</p>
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
      document.querySelectorAll('.time-filter').forEach(button => {
          button.addEventListener('click', () => {
              document.querySelector('.time-filter.active').classList.remove('active');
              button.classList.add('active');
              currentPeriod = button.dataset.period;
              currentPage = 1;
              loadBestsellers();
          });
      });

      document.getElementById('bookSearch').addEventListener('input', debounce(() => {
          currentPage = 1;
          loadBestsellers();
      }, 500));

      document.getElementById('sortSelect').addEventListener('change', () => {
          currentPage = 1;
          loadBestsellers();
      });

      document.getElementById('categoryFilter').addEventListener('change', () => {
          currentPage = 1;
          loadBestsellers();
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
          loadBestsellers();

          // Check if user is logged in by checking for user menu elements
          window.userLoggedIn = document.querySelector('.user-name') !== null;
      });
