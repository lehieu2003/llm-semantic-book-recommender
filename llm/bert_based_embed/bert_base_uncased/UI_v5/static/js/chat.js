// Chat functionality module
class ChatManager {
    constructor() {
        this.messageContainer = document.getElementById('messageContainer');
        this.messageInput = document.getElementById('messageInput');
        this.sendButton = document.getElementById('sendButton');
        this.loadingIndicator = document.getElementById('loadingIndicator');
        this.currentChatId = null;
        
        this.initializeEventListeners();
        this.loadChatHistory();
    }

    initializeEventListeners() {
        if (this.sendButton) {
            this.sendButton.addEventListener('click', () => this.sendMessage());
        }
        
        if (this.messageInput) {
            this.messageInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
            });
        }
    }

    async sendMessage() {
        const message = this.messageInput.value.trim();
        if (!message) return;

        // Disable input while processing
        this.setInputEnabled(false);
        
        // Add user message to chat
        this.addMessage(message, 'user');
        
        // Clear input
        this.messageInput.value = '';
        
        // Show loading indicator
        this.showLoading(true);

        try {
            const response = await fetch('/api/chat/message', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({ 
                    message: message,
                    chat_id: this.currentChatId
                })
            });

            if (response.status === 401) {
                // Authentication error - redirect to login
                const data = await response.json();
                window.location.href = data.redirect || '/login?next=/chat';
                return;
            }

            if (!response.ok) {
                throw new Error('Failed to send message');
            }

            const data = await response.json();
            
            // Update current chat ID if it's a new chat
            if (data.chat_id && !this.currentChatId) {
                this.currentChatId = data.chat_id;
            }
            
            // Add AI response to chat
            this.addMessage(data.response, 'assistant');
            
            // Add book recommendations if available
            if (data.books && data.books.length > 0) {
                this.addBookRecommendations(data.books);
            }
            
        } catch (error) {
            console.error('Error sending message:', error);
            this.addMessage('Sorry, I encountered an error. Please try again.', 'assistant', true);
        } finally {
            this.showLoading(false);
            this.setInputEnabled(true);
            this.messageInput.focus();
        }
    }

    addMessage(content, sender, isError = false) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}${isError ? ' error' : ''}`;
        
        // Format message content
        const formattedContent = this.formatMessageContent(content);
        messageDiv.innerHTML = formattedContent;
        
        this.messageContainer.appendChild(messageDiv);
        this.scrollToBottom();
    }

    addBookRecommendations(books) {
        const recommendationsDiv = document.createElement('div');
        recommendationsDiv.className = 'book-recommendations';
        
        const title = document.createElement('h4');
        title.textContent = 'Recommended Books:';
        recommendationsDiv.appendChild(title);
        
        const booksContainer = document.createElement('div');
        booksContainer.className = 'books-grid';
        
        books.forEach(book => {
            const bookCard = this.createBookCard(book);
            booksContainer.appendChild(bookCard);
        });
        
        recommendationsDiv.appendChild(booksContainer);
        this.messageContainer.appendChild(recommendationsDiv);
        this.scrollToBottom();
    }

    createBookCard(book) {
        const card = document.createElement('div');
        card.className = 'book-card';
        
        card.innerHTML = `
            <div class="book-info">
                <h5 class="book-title">${this.escapeHtml(book.title)}</h5>
                <p class="book-author">by ${this.escapeHtml(book.author || 'Unknown Author')}</p>
                ${book.description ? `<p class="book-description">${this.escapeHtml(book.description.substring(0, 150))}...</p>` : ''}
                <div class="book-meta">
                    ${book.category ? `<span class="book-category">${this.escapeHtml(book.category)}</span>` : ''}
                    ${book.similarity_score ? `<span class="similarity-score">${Math.round(book.similarity_score * 100)}% match</span>` : ''}
                </div>
            </div>
        `;
        
        return card;
    }

    formatMessageContent(content) {
        // Convert newlines to <br> tags
        content = content.replace(/\n/g, '<br>');
        
        // Make text within ** bold
        content = content.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        
        // Make text within * italic
        content = content.replace(/\*(.*?)\*/g, '<em>$1</em>');
        
        return content;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    setInputEnabled(enabled) {
        if (this.messageInput) {
            this.messageInput.disabled = !enabled;
        }
        if (this.sendButton) {
            this.sendButton.disabled = !enabled;
        }
    }

    showLoading(show) {
        if (this.loadingIndicator) {
            this.loadingIndicator.style.display = show ? 'block' : 'none';
        }
    }

    scrollToBottom() {
        if (this.messageContainer) {
            this.messageContainer.scrollTop = this.messageContainer.scrollHeight;
        }
    }

    async loadChatHistory() {
        try {
            const response = await fetch('/api/chat/history', {
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            
            if (response.status === 401) {
                // Authentication error - redirect to login
                const data = await response.json();
                window.location.href = data.redirect || '/login?next=/chat';
                return;
            }
            
            if (response.ok) {
                const data = await response.json();
                if (data.messages && data.messages.length > 0) {
                    data.messages.forEach(msg => {
                        this.addMessage(msg.content, msg.role);
                    });
                    this.currentChatId = data.chat_id;
                }
            }
        } catch (error) {
            console.error('Error loading chat history:', error);
        }
    }

    startNewChat() {
        this.currentChatId = null;
        this.messageContainer.innerHTML = '';
        this.messageInput.focus();
    }
}

// Export for use in other modules
window.ChatManager = ChatManager;
