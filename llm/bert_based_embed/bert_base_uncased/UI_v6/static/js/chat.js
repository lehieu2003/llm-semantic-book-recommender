let currentSessionId = null;
let isTyping = false;
let messageCounter = 0;

// Initialize app
window.onload = function () {
  loadChatSessions();
  setupTextareaAutoResize();
};

// Auto-resize textarea
function setupTextareaAutoResize() {
  const textarea = document.getElementById('messageInput');
  textarea.addEventListener('input', function () {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 120) + 'px';
  });
}

// Load all chat sessions
async function loadChatSessions() {
  try {
    const response = await fetch('/api/chat/sessions');
    const data = await response.json();

    const sessionsContainer = document.getElementById('chatSessions');
    sessionsContainer.innerHTML = '';

    if (data.sessions.length === 0) {
      // Create first session if none exist
      await createNewChat();
      return;
    }

    data.sessions.forEach((session) => {
      const sessionElement = createSessionElement(session);
      sessionsContainer.appendChild(sessionElement);
    });

    // Load the most recent session
    if (data.sessions.length > 0 && !currentSessionId) {
      loadChatSession(data.sessions[0].session_id);
    }
  } catch (error) {
    console.error('Error loading chat sessions:', error);
  }
}

// Create session element
function createSessionElement(session) {
  const div = document.createElement('div');
  div.className = 'session-item';
  div.onclick = () => loadChatSession(session.session_id);

  const timeAgo = getTimeAgo(session.updated_at);

  div.innerHTML = `
    <div class="session-title">${escapeHtml(session.title)}</div>
    <div class="session-meta">
      <span>${timeAgo}</span>
      <span>${session.message_count} tin nhắn</span>
    </div>
    <div class="session-actions">
      <button class="action-btn" onclick="event.stopPropagation(); renameSession('${
        session.session_id
      }')" title="Đổi tên">✏️</button>
      <button class="action-btn" onclick="event.stopPropagation(); deleteSession('${
        session.session_id
      }')" title="Xóa">🗑️</button>
    </div>
  `;

  div.dataset.sessionId = session.session_id;
  return div;
}

// Get time ago string
function getTimeAgo(timestamp) {
  const now = new Date();
  const time = new Date(timestamp);
  const diffMs = now - time;
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  const diffDays = Math.floor(diffHours / 24);

  if (diffDays > 0) return `${diffDays} ngày trước`;
  if (diffHours > 0) return `${diffHours} giờ trước`;
  return 'Vừa xong';
}

// Load specific chat session
async function loadChatSession(sessionId) {
  try {
    // Update active session
    document.querySelectorAll('.session-item').forEach((item) => {
      item.classList.remove('active');
    });
    document
      .querySelector(`[data-session-id="${sessionId}"]`)
      ?.classList.add('active');

    currentSessionId = sessionId;
    messageCounter = 0;

    const response = await fetch(`/api/chat/history/${sessionId}`);
    const data = await response.json();

    const messagesContainer = document.getElementById('chatMessages');
    messagesContainer.innerHTML = '';

    // Update chat title
    const chatTitle = document.getElementById('chatTitle');
    chatTitle.textContent = data.metadata?.title || 'New Chat';

    if (data.history && data.history.length > 0) {
      data.history.forEach((item) => {
        if (item.type === 'user') {
          addUserMessage(item.message, false);
        } else if (item.type === 'bot') {
          addBotMessage(item.message, item.books || [], false);
        }
      });
    } else {
      showWelcomeMessage();
    }

    // Close sidebar on mobile
    if (window.innerWidth <= 768) {
      toggleSidebar();
    }
  } catch (error) {
    console.error('Error loading chat session:', error);
  }
}

// Create new chat
async function createNewChat() {
  try {
    const response = await fetch('/api/chat/new', { method: 'POST' });
    const data = await response.json();

    await loadChatSessions(); // Reload sessions
    loadChatSession(data.session_id); // Load new session
  } catch (error) {
    console.error('Error creating new chat:', error);
  }
}

// Send message
async function sendMessage(event) {
  event.preventDefault();

  if (isTyping || !currentSessionId) return;

  const input = document.getElementById('messageInput');
  const message = input.value.trim();

  if (!message) return;

  // Hide welcome message
  const welcomeMessage = document.getElementById('welcomeMessage');
  if (welcomeMessage) {
    welcomeMessage.remove();
  }

  // Add user message to chat
  addUserMessage(message);
  input.value = '';
  input.style.height = 'auto';

  // Show typing indicator
  showTyping();

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: message,
        session_id: currentSessionId,
      }),
    });

    const data = await response.json();

    if (data.error) {
      addBotMessage('Xin lỗi, có lỗi xảy ra: ' + data.error, []);
    } else {
      addBotMessage(data.ai_response, data.books || []);
    }

    // Reload sessions to update titles and timestamps
    loadChatSessions();
  } catch (error) {
    console.error('Error:', error);
    addBotMessage('Xin lỗi, có lỗi kết nối. Vui lòng thử lại sau.', []);
  } finally {
    hideTyping();
  }
}

// Send example message
function sendExample(text) {
  const input = document.getElementById('messageInput');
  input.value = text;
  sendMessage(new Event('submit'));
}

// Add user message
function addUserMessage(message, scroll = true) {
  const messagesContainer = document.getElementById('chatMessages');
  const messageDiv = document.createElement('div');
  messageDiv.className = 'message user';
  messageDiv.innerHTML = `
    <div class="message-content">
      ${escapeHtml(message)}
    </div>
  `;
  messagesContainer.appendChild(messageDiv);
  if (scroll) scrollToBottom();
}

// Add bot message
function addBotMessage(message, books, scroll = true) {
  const messagesContainer = document.getElementById('chatMessages');
  const messageDiv = document.createElement('div');
  messageDiv.className = 'message bot';

  const messageId = messageCounter++;

  // Convert markdown-style formatting to HTML
  let formattedMessage = escapeHtml(message)
    .replace(/\n/g, '<br>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>') // Bold text
    .replace(/\*(.*?)\*/g, '<em>$1</em>') // Italic text
    .replace(/^\* (.+)/gm, '<li>$1</li>') // List items
    .replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>'); // Wrap consecutive list items in ul

  // Fix multiple consecutive lists
  formattedMessage = formattedMessage
    .replace(/<\/ul><br><ul>/g, '') // Remove breaks between lists
    .replace(/(<li>.*?<\/li>)(<br>)*(<li>)/g, '$1$3'); // Remove breaks between list items

  let booksHtml = '';
  if (books && books.length > 0) {
    booksHtml = `
      <div class="books-grid">
        ${books
          .map((book, index) => {
            const bookId = `${messageId}_${index}`;
            return `
            <div class="book-card">
              ${
                book.thumbnail
                  ? `<img src="${escapeHtml(
                      book.thumbnail
                    )}" alt="Book cover" class="book-thumbnail" onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
                    <div class="book-thumbnail" style="display:none;">📚 No Image</div>`
                  : `<div class="book-thumbnail">📚 No Image</div>`
              }
              <div class="book-content">
                <div class="book-title">📚 ${escapeHtml(book.title)}</div>
                <div class="book-author">✍️ ${escapeHtml(
                  book.authors
                )}</div>
                ${
                  book.isbn
                    ? `<div class="book-isbn">ISBN: ${escapeHtml(
                        book.isbn
                      )}</div>`
                    : ''
                }
                
                <div class="book-description collapsed" id="description-${bookId}">
                  <strong>Mô tả:</strong> ${escapeHtml(book.description)}
                </div>
                
                <div class="book-excerpt collapsed" id="excerpt-${bookId}">
                  <strong>Trích đoạn:</strong> ${escapeHtml(book.excerpt)}
                </div>
                
                <div class="book-footer">
                  <span class="book-similarity">Độ tương đồng: ${
                    book.similarity
                  }</span>
                  <button class="expand-btn" onclick="toggleExpand('${bookId}')" id="expand-btn-${bookId}">
                    <span id="expand-text-${bookId}">Xem thêm ▼</span>
                  </button>
                </div>
              </div>
            </div>
          `;
          })
          .join('')}
      </div>
    `;
  }

  messageDiv.innerHTML = `
    <div class="message-content">
      ${formattedMessage}
      ${booksHtml}
    </div>
  `;
  messagesContainer.appendChild(messageDiv);
  if (scroll) scrollToBottom();
}

// Toggle book expansion
function toggleExpand(bookId) {
  try {
    const description = document.getElementById(`description-${bookId}`);
    const excerpt = document.getElementById(`excerpt-${bookId}`);
    const expandText = document.getElementById(`expand-text-${bookId}`);

    if (!description || !excerpt || !expandText) {
      console.error('Could not find elements for bookId:', bookId);
      return;
    }

    const isCollapsed = description.classList.contains('collapsed');

    if (isCollapsed) {
      description.classList.remove('collapsed');
      excerpt.classList.remove('collapsed');
      expandText.innerHTML = 'Thu gọn ▲';
    } else {
      description.classList.add('collapsed');
      excerpt.classList.add('collapsed');
      expandText.innerHTML = 'Xem thêm ▼';
    }
  } catch (error) {
    console.error('Error in toggleExpand:', error, 'bookId:', bookId);
  }
}

// Show welcome message
function showWelcomeMessage() {
  const messagesContainer = document.getElementById('chatMessages');
  messagesContainer.innerHTML = `
    <div class="welcome-message" id="welcomeMessage">
      <h3>👋 Xin chào! Tôi có thể giúp bạn tìm sách</h3>
      <p>Hãy cho tôi biết bạn đang tìm sách gì. Tôi có thể:</p>
      <p>📖 Tìm sách cụ thể theo tên</p>
      <p>🎯 Gợi ý sách theo chủ đề hoặc thể loại</p>
      <p>✨ Phân tích ý định và đưa ra gợi ý phù hợp</p>

      <div class="examples">
        <div class="example" onclick="sendExample('Harry Potter')">
          💫 "Harry Potter" - Tìm sách Harry Potter
        </div>
        <div class="example" onclick="sendExample('sách giống Harry Potter')">
          🪄 "sách giống Harry Potter" - Tìm sách fantasy tương tự
        </div>
        <div class="example" onclick="sendExample('tiểu thuyết lãng mạn')">
          💕 "tiểu thuyết lãng mạn" - Khám phá sách romance
        </div>
        <div class="example" onclick="sendExample('5 cuốn sách về khoa học viễn tưởng')">
          🚀 "5 cuốn sách về khoa học viễn tưởng" - Tìm sci-fi
        </div>
      </div>
    </div>
  `;
}

// Typing indicator
function showTyping() {
  isTyping = true;
  document.getElementById('typingIndicator').style.display = 'block';
  document.getElementById('sendBtn').disabled = true;
  scrollToBottom();
}

function hideTyping() {
  isTyping = false;
  document.getElementById('typingIndicator').style.display = 'none';
  document.getElementById('sendBtn').disabled = false;
}

// Scroll to bottom
function scrollToBottom() {
  const messagesContainer = document.getElementById('chatMessages');
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Escape HTML
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Clear current chat - only removes messages, keeps the session
async function clearCurrentChat() {
  if (
    !currentSessionId ||
    !confirm(
      'Bạn có chắc muốn xóa lịch sử tin nhắn của cuộc trò chuyện này?'
    )
  )
    return;

  console.log(
    `🧹 Attempting to clear messages for session: ${currentSessionId}`
  );

  try {
    const response = await fetch(`/api/chat/clear/${currentSessionId}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const result = await response.json();
    console.log('Clear response:', result);

    if (response.ok && result.success) {
      showWelcomeMessage();
      messageCounter = 0;
      loadChatSessions(); // Reload to update session list
      console.log('✅ Successfully cleared chat messages');
    } else {
      console.error(
        'Failed to clear chat:',
        result.error || 'Unknown error'
      );
      alert(
        'Có lỗi khi xóa tin nhắn: ' +
          (result.error || 'Lỗi không xác định')
      );
    }
  } catch (error) {
    console.error('Error clearing chat:', error);
    alert('Có lỗi khi xóa tin nhắn');
  }
}

// Rename current chat
function renameCurrentChat() {
  if (!currentSessionId) return;

  const currentTitle = document.getElementById('chatTitle').textContent;
  document.getElementById('renameInput').value = currentTitle;
  document.getElementById('renameModal').style.display = 'block';
}

// Rename session
function renameSession(sessionId) {
  currentSessionId = sessionId;
  const sessionElement = document.querySelector(
    `[data-session-id="${sessionId}"]`
  );
  const currentTitle =
    sessionElement.querySelector('.session-title').textContent;
  document.getElementById('renameInput').value = currentTitle;
  document.getElementById('renameModal').style.display = 'block';
}

// Close rename modal
function closeRenameModal() {
  document.getElementById('renameModal').style.display = 'none';
}

// Confirm rename
async function confirmRename() {
  if (!currentSessionId) return;

  const newTitle = document.getElementById('renameInput').value.trim();
  if (!newTitle) return;

  try {
    const response = await fetch(`/api/chat/rename/${currentSessionId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: newTitle }),
    });

    if (response.ok) {
      document.getElementById('chatTitle').textContent = newTitle;
      loadChatSessions(); // Reload to update session list
      closeRenameModal();
    } else {
      alert('Có lỗi khi đổi tên chat');
    }
  } catch (error) {
    console.error('Error renaming chat:', error);
    alert('Có lỗi khi đổi tên chat');
  }
}

// Delete session
async function deleteSession(sessionId) {
  if (!confirm('Bạn có chắc muốn xóa cuộc trò chuyện này?')) return;

  console.log(`🗑️ Attempting to delete session: ${sessionId}`);

  try {
    const response = await fetch(`/api/chat/delete/${sessionId}`, {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    const result = await response.json();
    console.log('Delete response:', result);

    if (response.ok && result.success) {
      console.log('✅ Successfully deleted session');

      if (sessionId === currentSessionId) {
        // If deleting current session, create a new one
        await createNewChat();
      } else {
        loadChatSessions(); // Just reload sessions
      }
    } else {
      console.error(
        'Failed to delete session:',
        result.error || 'Unknown error'
      );
      alert(
        'Có lỗi khi xóa cuộc trò chuyện: ' +
          (result.error || 'Lỗi không xác định')
      );
    }
  } catch (error) {
    console.error('Error deleting session:', error);
    alert('Có lỗi khi xóa cuộc trò chuyện');
  }
}

// Logout function
async function logout() {
  if (!confirm('Bạn có chắc muốn đăng xuất?')) return;

  try {
    const response = await fetch('/api/auth/logout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });

    if (response.ok) {
      // Clear any local storage or session data if needed
      localStorage.clear();
      sessionStorage.clear();

      // Redirect to login page
      window.location.href = '/login';
    } else {
      alert('Có lỗi khi đăng xuất');
    }
  } catch (error) {
    console.error('Error during logout:', error);
    alert('Có lỗi khi đăng xuất');
  }
}

// Toggle sidebar for mobile
function toggleSidebar() {
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebarOverlay');

  sidebar.classList.toggle('open');
  overlay.classList.toggle('show');
}

// Handle Enter key
document
  .getElementById('messageInput')
  .addEventListener('keypress', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage(e);
    }
  });

// Handle rename modal Enter key
document
  .getElementById('renameInput')
  .addEventListener('keypress', function (e) {
    if (e.key === 'Enter') {
      confirmRename();
    }
  });

// Close modal when clicking outside
document
  .getElementById('renameModal')
  .addEventListener('click', function (e) {
    if (e.target === this) {
      closeRenameModal();
    }
  });
