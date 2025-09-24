      let currentUser = null;
      let currentBooksPage = 1;
      let totalBooksPages = 1;

      // Check authentication and get current user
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

          const result = await response.json();
          if (!result.success || result.user.role !== 'admin') {
            alert('Access denied. Admin privileges required.');
            window.location.href = '/login';
            return;
          }

          currentUser = result.user;
          loadDashboard();
        } catch (error) {
          console.error('Auth check failed:', error);
          window.location.href = '/login';
        }
      }

      // Load dashboard statistics
      async function loadDashboard() {
        try {
          const response = await fetch('/api/admin/stats', {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            displayStats(result.stats);
          }
        } catch (error) {
          console.error('Failed to load stats:', error);
          document.getElementById('statsContainer').innerHTML =
            '<div class="loading">Failed to load statistics</div>';
        }
      }

      // Display statistics
      function displayStats(stats) {
        const container = document.getElementById('statsContainer');
        container.innerHTML = `
          <div class="stat-card">
            <div class="stat-number">${stats.users.total}</div>
            <div class="stat-label">Total Users</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${stats.users.admins}</div>
            <div class="stat-label">Administrators</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${stats.users.regular_users}</div>
            <div class="stat-label">Regular Users</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${stats.users.active_last_7_days}</div>
            <div class="stat-label">Active (7 days)</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${
              stats.books ? stats.books.total : 0
            }</div>
            <div class="stat-label">Total Books</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${stats.chat.total_sessions}</div>
            <div class="stat-label">Chat Sessions</div>
          </div>
          <div class="stat-card">
            <div class="stat-number">${stats.chat.total_messages}</div>
            <div class="stat-label">Total Messages</div>
          </div>
        `;
      }

      // Load users with search functionality
      async function loadUsers() {
        try {
          const searchTerm = document.getElementById('userSearchInput').value;
          const params = new URLSearchParams();

          if (searchTerm) {
            params.append('search', searchTerm);
          }

          const response = await fetch(`/api/admin/users?${params}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            displayUsers(result.users);
          }
        } catch (error) {
          console.error('Failed to load users:', error);
          document.getElementById('usersTableContainer').innerHTML =
            '<div class="loading">Failed to load users</div>';
        }
      }

      // Search users
      function searchUsers() {
        clearTimeout(window.userSearchTimeout);
        window.userSearchTimeout = setTimeout(() => {
          loadUsers();
        }, 500);
      }

      // Show create user modal
      function showCreateUserModal() {
        const modal = document.getElementById('createUserModal');
        modal.classList.remove('hidden');
        setTimeout(() => {
          document.getElementById('createUsername').focus();
        }, 100);
      }

      // Close create user modal
      function closeCreateUserModal() {
        const modal = document.getElementById('createUserModal');
        modal.classList.add('hidden');
        document.getElementById('createUserForm').reset();
      }

      // Create user form submission
      document
        .getElementById('createUserForm')
        .addEventListener('submit', async function (e) {
          e.preventDefault();

          const userData = {
            username: document.getElementById('createUsername').value,
            email: document.getElementById('createEmail').value,
            full_name: document.getElementById('createFullName').value,
            password: document.getElementById('createPassword').value,
            role: document.getElementById('createRole').value,
          };

          try {
            const response = await fetch('/api/admin/users', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
              },
              body: JSON.stringify(userData),
            });

            const result = await response.json();
            if (result.success) {
              alert('User created successfully');
              closeCreateUserModal();
              loadUsers();
            } else {
              alert('Failed to create user: ' + result.message);
            }
          } catch (error) {
            console.error('Failed to create user:', error);
            alert('Failed to create user');
          }
        });

      // View user detail
      async function viewUserDetail(userId) {
        try {
          const response = await fetch(`/api/admin/users/${userId}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            displayUserDetail(result.user);
            const modal = document.getElementById('userDetailModal');
            modal.classList.remove('hidden');
          } else {
            alert('Failed to load user details: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to load user details:', error);
          alert('Failed to load user details');
        }
      }

      // Display user detail in modal
      function displayUserDetail(user) {
        const container = document.getElementById('userDetailContent');
        container.innerHTML = `
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px;">
            <div>
              <h4 style="margin: 0 0 15px 0; color: #2c3e50;">Basic Information</h4>
              <p style="margin: 8px 0;"><strong>User ID:</strong> ${
                user.user_id
              }</p>
              <p style="margin: 8px 0;"><strong>Username:</strong> ${
                user.username
              }</p>
              <p style="margin: 8px 0;"><strong>Email:</strong> ${
                user.email
              }</p>
              <p style="margin: 8px 0;"><strong>Full Name:</strong> ${
                user.full_name || 'N/A'
              }</p>
              <p style="margin: 8px 0;">
                <strong>Role:</strong>
                <span class="role-badge role-${
                  user.role
                }">${user.role.toUpperCase()}</span>
              </p>
              <p style="margin: 8px 0;">
                <strong>Status:</strong>
                <span class="status-badge status-${
                  user.is_active ? 'active' : 'inactive'
                }">
                  ${user.is_active ? 'ACTIVE' : 'INACTIVE'}
                </span>
              </p>
            </div>
            <div>
              <h4 style="margin: 0 0 15px 0; color: #2c3e50;">Activity Information</h4>
              <p style="margin: 8px 0;"><strong>Created:</strong> ${new Date(
                user.created_at
              ).toLocaleString()}</p>
              <p style="margin: 8px 0;"><strong>Updated:</strong> ${new Date(
                user.updated_at
              ).toLocaleString()}</p>
              <p style="margin: 8px 0;"><strong>Last Login:</strong> ${
                user.last_login
                  ? new Date(user.last_login).toLocaleString()
                  : 'Never'
              }</p>
            </div>
          </div>
        `;
      }

      // Close user detail modal
      function closeUserDetailModal() {
        const modal = document.getElementById('userDetailModal');
        modal.classList.add('hidden');
      }

      // Edit user
      async function editUser(userId) {
        try {
          const response = await fetch(`/api/admin/users/${userId}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            populateEditUserForm(result.user);
            const modal = document.getElementById('editUserModal');
            modal.classList.remove('hidden');
            setTimeout(() => {
              document.getElementById('editUsername').focus();
            }, 100);
          } else {
            alert('Failed to load user details: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to load user details for editing:', error);
          alert('Failed to load user details for editing');
        }
      }

      // Populate edit user form
      function populateEditUserForm(user) {
        document.getElementById('editUserId').value = user.user_id;
        document.getElementById('editUsername').value = user.username;
        document.getElementById('editEmail').value = user.email;
        document.getElementById('editFullName').value = user.full_name || '';
        document.getElementById('editRole').value = user.role;
      }

      // Close edit user modal
      function closeEditUserModal() {
        const modal = document.getElementById('editUserModal');
        modal.classList.add('hidden');
        document.getElementById('editUserForm').reset();
      }

      // Edit user form submission
      document
        .getElementById('editUserForm')
        .addEventListener('submit', async function (e) {
          e.preventDefault();

          const userId = document.getElementById('editUserId').value;
          const userData = {
            username: document.getElementById('editUsername').value,
            email: document.getElementById('editEmail').value,
            full_name: document.getElementById('editFullName').value,
            role: document.getElementById('editRole').value,
          };

          try {
            const response = await fetch(`/api/admin/users/${userId}`, {
              method: 'PUT',
              headers: {
                'Content-Type': 'application/json',
                Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
              },
              body: JSON.stringify(userData),
            });

            const result = await response.json();
            if (result.success) {
              alert('User updated successfully');
              closeEditUserModal();
              loadUsers();
            } else {
              alert('Failed to update user: ' + result.message);
            }
          } catch (error) {
            console.error('Failed to update user:', error);
            alert('Failed to update user');
          }
        });

      // Confirmation dialog variables
      let confirmCallback = null;

      // Show confirmation dialog
      function showConfirmDialog(
        title,
        message,
        callback,
        buttonText = 'Confirm'
      ) {
        document.getElementById('confirmTitle').textContent = title;
        document.getElementById('confirmMessage').textContent = message;
        document.getElementById('confirmButton').textContent = buttonText;
        confirmCallback = callback;

        const dialog = document.getElementById('confirmDialog');
        dialog.classList.remove('hidden');
      }

      // Close confirmation dialog
      function closeConfirmDialog() {
        const dialog = document.getElementById('confirmDialog');
        dialog.classList.add('hidden');
        confirmCallback = null;
      }

      // Confirm action
      function confirmAction() {
        if (confirmCallback) {
          confirmCallback();
        }
        closeConfirmDialog();
      }

      // Delete user with confirmation
      function deleteUser(userId, username) {
        showConfirmDialog(
          'Delete User',
          `Are you sure you want to delete user "${username}"? This action cannot be undone.`,
          async () => {
            try {
              const response = await fetch(`/api/admin/users/${userId}`, {
                method: 'DELETE',
                headers: {
                  Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
                },
              });

              const result = await response.json();
              if (result.success) {
                alert('User deleted successfully');
                loadUsers();
              } else {
                alert('Failed to delete user: ' + result.message);
              }
            } catch (error) {
              console.error('Failed to delete user:', error);
              alert('Failed to delete user');
            }
          },
          'Delete'
        );
      }

      // Display users table
      function displayUsers(users) {
        const container = document.getElementById('usersTableContainer');
        const tableHTML = `
          <table>
            <thead>
              <tr>
                <th>Username</th>
                <th>Email</th>
                <th>Full Name</th>
                <th>Role</th>
                <th>Status</th>
                <th>Last Login</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${users
                .map(
                  (user) => `
                <tr>
                  <td>${user.username}</td>
                  <td title="${user.email}">${
                    user.email.length > 10
                      ? user.email.slice(0, 10) + '...'
                      : user.email
                  }</td>
                  <td>${user.full_name || 'N/A'}</td>
                  <td>
                    <span class="role-badge role-${
                      user.role
                    }">${user.role.toUpperCase()}</span>
                  </td>
                  <td>
                    <span class="status-badge status-${
                      user.is_active ? 'active' : 'inactive'
                    }">
                      ${user.is_active ? 'ACTIVE' : 'INACTIVE'}
                    </span>
                  </td>
                  <td>${
                    user.last_login
                      ? new Date(user.last_login).toLocaleDateString()
                      : 'Never'
                  }</td>
                  <td>
                    <div style="display: flex; gap: 4px; justify-content: center; flex-wrap: wrap;">
                      <button class="icon-btn btn-view" onclick="viewUserDetail('${
                        user.user_id
                      }')" title="View Details">
                        👁️
                      </button>
                      ${
                        user.user_id !== currentUser.user_id
                          ? `
                        <button class="icon-btn btn-edit" onclick="editUser('${user.user_id}')" title="Edit User">
                          ✏️
                        </button>
                        <button class="icon-btn btn-delete"
                                onclick="deleteUser('${user.user_id}', '${user.username}')"
                                title="Delete User">
                          🗑️
                        </button>
                      `
                          : '<em style="color: #6c757d;">Current User</em>'
                      }
                    </div>
                  </td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        `;
        container.innerHTML = tableHTML;
      }

      // Change user role
      async function changeUserRole(userId, newRole) {
        if (
          !confirm(
            `Are you sure you want to change this user's role to ${newRole}?`
          )
        ) {
          return;
        }

        try {
          const response = await fetch(`/api/admin/users/${userId}/role`, {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/json',
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
            body: JSON.stringify({ role: newRole }),
          });

          const result = await response.json();
          if (result.success) {
            alert('User role updated successfully');
            loadUsers(); // Reload users table
          } else {
            alert('Failed to update user role: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to change user role:', error);
          alert('Failed to update user role');
        }
      }

      // Load books
      async function loadBooks(page = 1) {
        currentBooksPage = page;
        const limit = document.getElementById('booksPerPage').value;
        const search = document.getElementById('bookSearchInput').value;

        try {
          const params = new URLSearchParams({
            page: page,
            limit: limit,
          });

          if (search) {
            params.append('search', search);
          }

          const response = await fetch(`/api/admin/books?${params}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            displayBooks(result.books);
            displayBooksPagination(result.pagination);
          }
        } catch (error) {
          console.error('Failed to load books:', error);
          document.getElementById('booksTableContainer').innerHTML =
            '<div class="loading">Failed to load books</div>';
        }
      }

      // Display books table
      function displayBooks(books) {
        const container = document.getElementById('booksTableContainer');
        const tableHTML = `
          <table class="books-table">
            <thead>
              <tr>
                <th>No</th>
                <th>Cover</th>
                <th>Title & Authors</th>
                <th>ISBN-13</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${books
                .map(
                  (book, index) => `
                <tr>
                  <td>${
                    (currentBooksPage - 1) *
                      parseInt(document.getElementById('booksPerPage').value) +
                    index +
                    1
                  }</td>
                  <td>
                    ${
                      book.thumbnail
                        ? `<img src="${book.thumbnail}" alt="Cover" style="width: 50px; height: 75px; object-fit: cover; border-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">`
                        : '<div style="width: 50px; height: 75px; background: #f0f0f0; display: flex; align-items: center; justify-content: center; font-size: 10px; border-radius: 4px; color: #999;">No Cover</div>'
                    }
                  </td>
                  <td>
                    <div class="book-title" title="${book.title}">${
                    book.title
                  }</div>
                    <div class="book-authors" title="${book.authors}">${
                    book.authors
                  }</div>
                  </td>
                  <td>
                    <span style="font-family: monospace; font-size: 12px; background: #f8f9fa; padding: 2px 6px; border-radius: 3px;">${
                      book.isbn13
                    }</span>
                  </td>
                  <td>
                    <div style="display: flex; gap: 4px; justify-content: center;">
                      <button class="icon-btn btn-view" onclick="viewBookDetail('${
                        book.isbn13
                      }')" title="View Details">
                        👁️
                      </button>
                      <button class="icon-btn btn-edit" onclick="editBook('${
                        book.isbn13
                      }')" title="Edit Book">
                        ✏️
                      </button>
                      <button class="icon-btn btn-delete" onclick="deleteBook('${
                        book.isbn13
                      }')" title="Delete Book">
                        🗑️
                      </button>
                    </div>
                  </td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        `;
        container.innerHTML = tableHTML;
      }

      // Display books pagination
      function displayBooksPagination(pagination) {
        const container = document.getElementById('booksPagination');
        totalBooksPages = pagination.total_pages;

        let paginationHTML = `
          <div class="pagination-container">
            <div class="pagination-controls">
              <button class="pagination-btn" onclick="loadBooks(${
                currentBooksPage - 1
              })" ${currentBooksPage <= 1 ? 'disabled' : ''}>
                ← Previous
              </button>
              <div class="page-info">
                <span class="page-counter">${currentBooksPage}/${totalBooksPages}</span>
              </div>
              <button class="pagination-btn" onclick="loadBooks(${
                currentBooksPage + 1
              })" ${currentBooksPage >= totalBooksPages ? 'disabled' : ''}>
                Next →
              </button>
            </div>
            <div class="total-count">
              📚 Total: ${pagination.total_books} books
            </div>
          </div>
        `;

        container.innerHTML = paginationHTML;
      }

      // Search books
      function searchBooks() {
        clearTimeout(window.searchTimeout);
        window.searchTimeout = setTimeout(() => {
          loadBooks(1);
        }, 500);
      }

      // Show add book modal
      function showAddBookModal() {
        const modal = document.getElementById('addBookModal');
        modal.classList.remove('hidden');
        // Focus on first input
        setTimeout(() => {
          document.getElementById('bookIsbn').focus();
        }, 100);
      }

      // Close add book modal
      function closeAddBookModal() {
        const modal = document.getElementById('addBookModal');
        modal.classList.add('hidden');
        document.getElementById('addBookForm').reset();
      }

      // Show edit book modal
      function showEditBookModal(isbn) {
        // First, get the book details
        viewBookForEdit(isbn);
      }

      // Close edit book modal
      function closeEditBookModal() {
        const modal = document.getElementById('editBookModal');
        modal.classList.add('hidden');
        document.getElementById('editBookForm').reset();
      }

      // Get book details for editing
      async function viewBookForEdit(isbn) {
        try {
          const response = await fetch(`/api/admin/books/${isbn}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            populateEditForm(result.book);
            const modal = document.getElementById('editBookModal');
            modal.classList.remove('hidden');
            // Focus on first editable input
            setTimeout(() => {
              document.getElementById('editBookTitle').focus();
            }, 100);
          } else {
            alert('Failed to load book details: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to load book details for editing:', error);
          alert('Failed to load book details for editing');
        }
      }

      // Populate edit form with book data
      function populateEditForm(book) {
        document.getElementById('editBookIsbn').value = book.isbn13 || '';
        document.getElementById('editBookIsbn10').value = book.isbn10 || '';
        document.getElementById('editBookTitle').value = book.title || '';
        document.getElementById('editBookTitleSubtitle').value =
          book.title_and_subtitle || '';
        document.getElementById('editBookAuthors').value = book.authors || '';
        document.getElementById('editBookCategories').value =
          book.categories || '';
        document.getElementById('editBookSimpleCategories').value =
          book.simple_categories || '';
        document.getElementById('editBookDescription').value =
          book.description || '';
        document.getElementById('editBookTaggedDescription').value =
          book.tagged_description || '';
        document.getElementById('editBookThumbnail').value =
          book.thumbnail || '';
        document.getElementById('editBookPublishedYear').value =
          book.published_year || '';
        document.getElementById('editBookAverageRating').value =
          book.average_rating || '';
        document.getElementById('editBookNumPages').value =
          book.num_pages || '';
        document.getElementById('editBookRatingsCount').value =
          book.ratings_count || '';
      }

      // Edit book form submission
      document
        .getElementById('editBookForm')
        .addEventListener('submit', async function (e) {
          e.preventDefault();

          const isbn = document.getElementById('editBookIsbn').value;
          const bookData = {
            isbn10: document.getElementById('editBookIsbn10').value,
            title: document.getElementById('editBookTitle').value,
            title_and_subtitle: document.getElementById('editBookTitleSubtitle')
              .value,
            authors: document.getElementById('editBookAuthors').value,
            categories: document.getElementById('editBookCategories').value,
            simple_categories: document.getElementById(
              'editBookSimpleCategories'
            ).value,
            description: document.getElementById('editBookDescription').value,
            tagged_description: document.getElementById(
              'editBookTaggedDescription'
            ).value,
            thumbnail: document.getElementById('editBookThumbnail').value,
            published_year: document.getElementById('editBookPublishedYear')
              .value
              ? parseInt(document.getElementById('editBookPublishedYear').value)
              : null,
            average_rating: document.getElementById('editBookAverageRating')
              .value
              ? parseFloat(
                  document.getElementById('editBookAverageRating').value
                )
              : null,
            num_pages: document.getElementById('editBookNumPages').value
              ? parseInt(document.getElementById('editBookNumPages').value)
              : null,
            ratings_count: document.getElementById('editBookRatingsCount').value
              ? parseInt(document.getElementById('editBookRatingsCount').value)
              : null,
          };

          // Remove empty values
          Object.keys(bookData).forEach((key) => {
            if (bookData[key] === '' || bookData[key] === null) {
              delete bookData[key];
            }
          });

          try {
            const response = await fetch(`/api/admin/books/${isbn}`, {
              method: 'PUT',
              headers: {
                'Content-Type': 'application/json',
                Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
              },
              body: JSON.stringify(bookData),
            });

            const result = await response.json();
            if (result.success) {
              alert('Book updated successfully');
              closeEditBookModal();
              loadBooks(currentBooksPage);
            } else {
              alert('Failed to update book: ' + result.message);
            }
          } catch (error) {
            console.error('Failed to update book:', error);
            alert('Failed to update book');
          }
        });

      // View book detail
      async function viewBookDetail(isbn) {
        try {
          const response = await fetch(`/api/admin/books/${isbn}`, {
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            displayBookDetail(result.book);
            const modal = document.getElementById('bookDetailModal');
            modal.classList.remove('hidden');
          } else {
            alert('Failed to load book details: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to load book details:', error);
          alert('Failed to load book details');
        }
      }

      // Display book detail in modal
      function displayBookDetail(book) {
        const container = document.getElementById('bookDetailContent');
        container.innerHTML = `
          <div style="display: flex; gap: 20px; margin-bottom: 20px;">
            <div style="flex-shrink: 0;">
              ${
                book.thumbnail
                  ? `<img src="${book.thumbnail}" alt="Cover" style="width: 120px; height: 180px; object-fit: cover; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">`
                  : '<div style="width: 120px; height: 180px; background: #f0f0f0; display: flex; align-items: center; justify-content: center; border-radius: 8px; color: #666;">No Image</div>'
              }
            </div>
            <div style="flex: 1;">
              <h3 style="margin: 0 0 10px 0; color: #2c3e50;">${book.title}</h3>
              ${
                book.title_and_subtitle
                  ? `<h4 style="margin: 0 0 10px 0; color: #666; font-weight: normal;">${book.title_and_subtitle}</h4>`
                  : ''
              }
              <p style="margin: 5px 0; color: #666;"><strong>Authors:</strong> ${
                book.authors
              }</p>
              <p style="margin: 5px 0; color: #666;"><strong>ISBN-13:</strong> ${
                book.isbn13
              }</p>
              ${
                book.isbn10
                  ? `<p style="margin: 5px 0; color: #666;"><strong>ISBN-10:</strong> ${book.isbn10}</p>`
                  : ''
              }
              ${
                book.published_year
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Published Year:</strong> ${book.published_year}</p>`
                  : ''
              }
              ${
                book.num_pages
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Pages:</strong> ${book.num_pages}</p>`
                  : ''
              }
              ${
                book.average_rating
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Average Rating:</strong> ${book.average_rating}/5</p>`
                  : ''
              }
              ${
                book.ratings_count
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Ratings Count:</strong> ${book.ratings_count}</p>`
                  : ''
              }
              ${
                book.categories
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Categories:</strong> ${book.categories}</p>`
                  : ''
              }
              ${
                book.simple_categories
                  ? `<p style="margin: 5px 0; color: #666;"><strong>Simple Categories:</strong> ${book.simple_categories}</p>`
                  : ''
              }
            </div>
          </div>
          ${
            book.description
              ? `
            <div style="border-top: 1px solid #e9ecef; padding-top: 20px;">
              <h4 style="color: #2c3e50; margin-bottom: 10px;">Description</h4>
              <p style="line-height: 1.6; color: #495057;">${book.description}</p>
            </div>
          `
              : ''
          }
          ${
            book.tagged_description
              ? `
            <div style="border-top: 1px solid #e9ecef; padding-top: 20px;">
              <h4 style="color: #2c3e50; margin-bottom: 10px;">Tagged Description</h4>
              <p style="line-height: 1.6; color: #495057;">${book.tagged_description}</p>
            </div>
          `
              : ''
          }
        `;
      }

      // Close book detail modal
      function closeBookDetailModal() {
        const modal = document.getElementById('bookDetailModal');
        modal.classList.add('hidden');
      }

      // Close modal when clicking outside - fix event listener
      window.addEventListener('DOMContentLoaded', function () {
        const addModal = document.getElementById('addBookModal');
        const editModal = document.getElementById('editBookModal');
        const detailModal = document.getElementById('bookDetailModal');
        const createUserModal = document.getElementById('createUserModal');
        const editUserModal = document.getElementById('editUserModal');
        const userDetailModal = document.getElementById('userDetailModal');
        const confirmDialog = document.getElementById('confirmDialog');

        // Add click outside to close functionality for all modals
        const modals = [
          { modal: addModal, closeFunc: closeAddBookModal },
          { modal: editModal, closeFunc: closeEditBookModal },
          { modal: detailModal, closeFunc: closeBookDetailModal },
          { modal: createUserModal, closeFunc: closeCreateUserModal },
          { modal: editUserModal, closeFunc: closeEditUserModal },
          { modal: userDetailModal, closeFunc: closeUserDetailModal },
          { modal: confirmDialog, closeFunc: closeConfirmDialog },
        ];

        modals.forEach(({ modal, closeFunc }) => {
          modal.addEventListener('click', function (e) {
            if (e.target === modal) {
              closeFunc();
            }
          });
        });

        // Close modal with Escape key
        document.addEventListener('keydown', function (e) {
          if (e.key === 'Escape') {
            if (!addModal.classList.contains('hidden')) {
              closeAddBookModal();
            }
            if (!editModal.classList.contains('hidden')) {
              closeEditBookModal();
            }
            if (!detailModal.classList.contains('hidden')) {
              closeBookDetailModal();
            }
            if (!createUserModal.classList.contains('hidden')) {
              closeCreateUserModal();
            }
            if (!editUserModal.classList.contains('hidden')) {
              closeEditUserModal();
            }
            if (!userDetailModal.classList.contains('hidden')) {
              closeUserDetailModal();
            }
            if (!confirmDialog.classList.contains('hidden')) {
              closeConfirmDialog();
            }
          }
        });
      });

      // Add book form submission
      document
        .getElementById('addBookForm')
        .addEventListener('submit', async function (e) {
          e.preventDefault();

          const bookData = {
            isbn13: document.getElementById('bookIsbn').value,
            title: document.getElementById('bookTitle').value,
            authors: document.getElementById('bookAuthors').value,
            description: document.getElementById('bookDescription').value,
            thumbnail: document.getElementById('bookThumbnail').value,
          };

          try {
            const response = await fetch('/api/admin/books', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
              },
              body: JSON.stringify(bookData),
            });

            const result = await response.json();
            if (result.success) {
              alert('Book added successfully');
              closeAddBookModal();
              loadBooks(currentBooksPage);
            } else {
              alert('Failed to add book: ' + result.message);
            }
          } catch (error) {
            console.error('Failed to add book:', error);
            alert('Failed to add book');
          }
        });

      // Edit book
      function editBook(isbn) {
        showEditBookModal(isbn);
      }

      // Delete book
      async function deleteBook(isbn) {
        if (!confirm('Are you sure you want to delete this book?')) {
          return;
        }

        try {
          const response = await fetch(`/api/admin/books/${isbn}`, {
            method: 'DELETE',
            headers: {
              Authorization: 'Bearer ' + localStorage.getItem('auth_token'),
            },
          });

          const result = await response.json();
          if (result.success) {
            alert('Book deleted successfully');
            loadBooks(currentBooksPage);
          } else {
            alert('Failed to delete book: ' + result.message);
          }
        } catch (error) {
          console.error('Failed to delete book:', error);
          alert('Failed to delete book');
        }
      }

      // Show section
      function showSection(section) {
        // Hide all sections
        document
          .querySelectorAll('section')
          .forEach((s) => s.classList.add('hidden'));

        // Remove active class from nav links
        document
          .querySelectorAll('.nav-link')
          .forEach((l) => l.classList.remove('active'));

        // Show selected section
        document
          .getElementById(section + '-section')
          .classList.remove('hidden');

        // Add active class to clicked nav link
        event.target.classList.add('active');

        // Load data for section
        if (section === 'users') {
          loadUsers();
        } else if (section === 'books') {
          loadBooks();
        } else if (section === 'bookshelves') {
          loadBookshelves();
        } else if (section === 'favorites') {
          loadFavorites();
        } else if (section === 'dashboard') {
          loadDashboard();
        }
      }

      // ==================== BOOKSHELF MANAGEMENT ====================

      let currentBookshelvesPage = 1;
      let totalBookshelvesPages = 1;

      // Load bookshelves
      async function loadBookshelves(page = 1) {
        currentBookshelvesPage = page;
        const limit = document.getElementById('bookshelvesPerPage').value;
        const search = document.getElementById('bookshelfSearchInput').value;
        const userFilter = document.getElementById('bookshelfUserFilter').value;

        try {
          const token = localStorage.getItem('auth_token');
          const params = new URLSearchParams({
            page: page,
            limit: limit,
            search: search,
            user_filter: userFilter,
          });

          const response = await fetch(`/api/admin/bookshelves?${params}`, {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          });

          const data = await response.json();
          if (data.success) {
            displayBookshelves(data.bookshelves);
            displayBookshelfPagination(data.pagination);
          } else {
            document.getElementById('bookshelvesTableContainer').innerHTML =
              '<div class="loading">Error loading bookshelves</div>';
          }
        } catch (error) {
          console.error('Error loading bookshelves:', error);
          document.getElementById('bookshelvesTableContainer').innerHTML =
            '<div class="loading">Error loading bookshelves</div>';
        }
      }

      // Display bookshelves table
      function displayBookshelves(bookshelves) {
        const container = document.getElementById('bookshelvesTableContainer');

        if (bookshelves.length === 0) {
          container.innerHTML =
            '<div class="loading">No bookshelves found</div>';
          return;
        }

        const table = `
          <table class="books-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Book</th>
                <th>Status</th>
                <th>Progress</th>
                <th>Rating</th>
                <th>Added</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${bookshelves
                .map(
                  (item) => `
                <tr>
                  <td>
                    <div style="font-weight: 600;">${item.username}</div>
                    <div style="font-size: 12px; color: #666;">${
                      item.email
                    }</div>
                  </td>
                  <td>
                    <div class="book-title">${item.title}</div>
                    <div class="book-authors">${item.authors}</div>
                  </td>
                  <td>
                    <span class="status-badge ${getStatusClass(item.status)}">
                      ${formatStatus(item.status)}
                    </span>
                  </td>
                  <td style="text-align: center;">
                    ${item.progress ? item.progress + '%' : '-'}
                  </td>
                  <td style="text-align: center;">
                    ${item.personal_rating ? '⭐ ' + item.personal_rating : '-'}
                  </td>
                  <td style="font-size: 12px;">
                    ${new Date(item.added_at).toLocaleDateString()}
                  </td>
                  <td style="text-align: center;">
                    <button class="icon-btn btn-edit" onclick="editBookshelfItem('${
                      item.id
                    }')" title="Edit">
                      ✏️
                    </button>
                    <button class="icon-btn btn-delete" onclick="deleteBookshelfItem('${
                      item.id
                    }', '${item.title}')" title="Delete">
                      🗑️
                    </button>
                  </td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        `;

        container.innerHTML = table;
      }

      // Helper function to get status class
      function getStatusClass(status) {
        switch (status) {
          case 'read':
            return 'status-active';
          case 'currently_reading':
            return 'status-reading';
          case 'want_to_read':
            return 'status-want';
          default:
            return '';
        }
      }

      // Helper function to format status
      function formatStatus(status) {
        switch (status) {
          case 'read':
            return 'Read';
          case 'currently_reading':
            return 'Reading';
          case 'want_to_read':
            return 'Want to Read';
          default:
            return status;
        }
      }

      // Display bookshelf pagination
      function displayBookshelfPagination(pagination) {
        const container = document.getElementById('bookshelvesPagination');

        container.innerHTML = `
          <div class="pagination-container">
            <div class="pagination-controls">
              <button class="pagination-btn" ${
                pagination.current_page === 1 ? 'disabled' : ''
              }
                      onclick="loadBookshelves(${pagination.current_page - 1})">
                Previous
              </button>
              <span class="page-info">
                <span class="page-counter">Page ${pagination.current_page} of ${
          pagination.total_pages
        }</span>
              </span>
              <button class="pagination-btn" ${
                pagination.current_page === pagination.total_pages
                  ? 'disabled'
                  : ''
              }
                      onclick="loadBookshelves(${pagination.current_page + 1})">
                Next
              </button>
            </div>
            <div class="total-count">
              Total: ${pagination.total_count} items
            </div>
          </div>
        `;
      }

      // Search bookshelves
      function searchBookshelves() {
        loadBookshelves(1);
      }

      // Edit bookshelf item
      async function editBookshelfItem(bookshelfId) {
        try {
          // Show modal and populate with current data
          document
            .getElementById('editBookshelfModal')
            .classList.remove('hidden');

          // Store the bookshelf ID for form submission
          document
            .getElementById('editBookshelfForm')
            .setAttribute('data-bookshelf-id', bookshelfId);
        } catch (error) {
          console.error('Error editing bookshelf item:', error);
          alert('Failed to edit bookshelf item');
        }
      }

      // Close edit bookshelf modal
      function closeEditBookshelfModal() {
        document.getElementById('editBookshelfModal').classList.add('hidden');
        document.getElementById('editBookshelfForm').reset();
      }

      // Delete bookshelf item
      function deleteBookshelfItem(bookshelfId, bookTitle) {
        showConfirmDialog(
          'Delete Bookshelf Item',
          `Are you sure you want to delete "${bookTitle}" from this user's bookshelf?`,
          async () => {
            try {
              const token = localStorage.getItem('auth_token');
              const response = await fetch(
                `/api/admin/bookshelves/${bookshelfId}`,
                {
                  method: 'DELETE',
                  headers: {
                    Authorization: `Bearer ${token}`,
                  },
                }
              );

              const data = await response.json();
              if (data.success) {
                alert('Bookshelf item deleted successfully');
                loadBookshelves(currentBookshelvesPage);
              } else {
                alert(data.message || 'Failed to delete bookshelf item');
              }
            } catch (error) {
              console.error('Error deleting bookshelf item:', error);
              alert('Failed to delete bookshelf item');
            }
          }
        );
      }

      // ==================== FAVORITES MANAGEMENT ====================

      let currentFavoritesPage = 1;
      let totalFavoritesPages = 1;

      // Load favorites
      async function loadFavorites(page = 1) {
        currentFavoritesPage = page;
        const limit = document.getElementById('favoritesPerPage').value;
        const search = document.getElementById('favoritesSearchInput').value;
        const userFilter = document.getElementById('favoritesUserFilter').value;

        try {
          const token = localStorage.getItem('auth_token');
          const params = new URLSearchParams({
            page: page,
            limit: limit,
            search: search,
            user_filter: userFilter,
          });

          const response = await fetch(`/api/admin/favorites?${params}`, {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          });

          const data = await response.json();
          if (data.success) {
            displayFavorites(data.favorites);
            displayFavoritesPagination(data.pagination);
          } else {
            document.getElementById('favoritesTableContainer').innerHTML =
              '<div class="loading">Error loading favorites</div>';
          }
        } catch (error) {
          console.error('Error loading favorites:', error);
          document.getElementById('favoritesTableContainer').innerHTML =
            '<div class="loading">Error loading favorites</div>';
        }
      }

      // Display favorites table
      function displayFavorites(favorites) {
        const container = document.getElementById('favoritesTableContainer');

        if (favorites.length === 0) {
          container.innerHTML = '<div class="loading">No favorites found</div>';
          return;
        }

        const table = `
          <table class="books-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Book</th>
                <th>Reason</th>
                <th>Tags</th>
                <th>Added</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${favorites
                .map(
                  (item) => `
                <tr>
                  <td>
                    <div style="font-weight: 600;">${item.username}</div>
                    <div style="font-size: 12px; color: #666;">${
                      item.email
                    }</div>
                  </td>
                  <td>
                    <div class="book-title">${item.title}</div>
                    <div class="book-authors">${item.authors}</div>
                  </td>
                  <td style="max-width: 200px; overflow: hidden; text-overflow: ellipsis;">
                    ${item.favorite_reason || '-'}
                  </td>
                  <td>
                    ${
                      item.tags && item.tags.length > 0
                        ? item.tags
                            .map(
                              (tag) =>
                                `<span style="background: #e7f3ff; padding: 2px 6px; border-radius: 10px; font-size: 11px; margin: 1px;">${tag}</span>`
                            )
                            .join(' ')
                        : '-'
                    }
                  </td>
                  <td style="font-size: 12px;">
                    ${new Date(item.created_at).toLocaleDateString()}
                  </td>
                  <td style="text-align: center;">
                    <button class="icon-btn btn-edit" onclick="editFavoriteItem('${
                      item.id
                    }')" title="Edit">
                      ✏️
                    </button>
                    <button class="icon-btn btn-delete" onclick="deleteFavoriteItem('${
                      item.id
                    }', '${item.title}')" title="Delete">
                      🗑️
                    </button>
                  </td>
                </tr>
              `
                )
                .join('')}
            </tbody>
          </table>
        `;

        container.innerHTML = table;
      }

      // Display favorites pagination
      function displayFavoritesPagination(pagination) {
        const container = document.getElementById('favoritesPagination');

        container.innerHTML = `
          <div class="pagination-container">
            <div class="pagination-controls">
              <button class="pagination-btn" ${
                pagination.current_page === 1 ? 'disabled' : ''
              }
                      onclick="loadFavorites(${pagination.current_page - 1})">
                Previous
              </button>
              <span class="page-info">
                <span class="page-counter">Page ${pagination.current_page} of ${
          pagination.total_pages
        }</span>
              </span>
              <button class="pagination-btn" ${
                pagination.current_page === pagination.total_pages
                  ? 'disabled'
                  : ''
              }
                      onclick="loadFavorites(${pagination.current_page + 1})">
                Next
              </button>
            </div>
            <div class="total-count">
              Total: ${pagination.total_count} items
            </div>
          </div>
        `;
      }

      // Search favorites
      function searchFavorites() {
        loadFavorites(1);
      }

      // Edit favorite item
      async function editFavoriteItem(favoriteId) {
        try {
          // Show modal and populate with current data
          document
            .getElementById('editFavoriteModal')
            .classList.remove('hidden');

          // Store the favorite ID for form submission
          document
            .getElementById('editFavoriteForm')
            .setAttribute('data-favorite-id', favoriteId);
        } catch (error) {
          console.error('Error editing favorite item:', error);
          alert('Failed to edit favorite item');
        }
      }

      // Close edit favorite modal
      function closeEditFavoriteModal() {
        document.getElementById('editFavoriteModal').classList.add('hidden');
        document.getElementById('editFavoriteForm').reset();
      }

      // Delete favorite item
      function deleteFavoriteItem(favoriteId, bookTitle) {
        showConfirmDialog(
          'Delete Favorite Item',
          `Are you sure you want to delete "${bookTitle}" from this user's favorites?`,
          async () => {
            try {
              const token = localStorage.getItem('auth_token');
              const response = await fetch(
                `/api/admin/favorites/${favoriteId}`,
                {
                  method: 'DELETE',
                  headers: {
                    Authorization: `Bearer ${token}`,
                  },
                }
              );

              const data = await response.json();
              if (data.success) {
                alert('Favorite item deleted successfully');
                loadFavorites(currentFavoritesPage);
              } else {
                alert(data.message || 'Failed to delete favorite item');
              }
            } catch (error) {
              console.error('Error deleting favorite item:', error);
              alert('Failed to delete favorite item');
            }
          }
        );
      }

      // Logout
      function logout() {
        localStorage.removeItem('auth_token');
        window.location.href = '/login';
      }

      // Initialize
      window.addEventListener('load', checkAuth);
