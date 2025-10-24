# Ví Dụ Sử Dụng API Chat Cộng Đồng

## Tổng Quan

Tài liệu này cung cấp các ví dụ thực tế về cách sử dụng API Chat Cộng Đồng.

---

## 1. Flow Tìm Kiếm và Kết Bạn

### Bước 1: Tìm kiếm người dùng

```bash
# Tìm kiếm người dùng theo tên
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/users/search?query=john&limit=10' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

**Response:**

```json
[
  {
    "id": "e83ba6af-59de-45ac-bfbd-2dac7825f928",
    "username": "john_doe",
    "email": "john@example.com",
    "full_name": "John Doe",
    "avatar_url": null,
    "created_at": "2025-10-20T10:00:00Z",
    "connection_status": null,
    "connection_id": null,
    "is_request_sender": null
  }
]
```

### Bước 2: Gửi lời mời kết bạn

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/connections' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "connected_user_id": "e83ba6af-59de-45ac-bfbd-2dac7825f928"
  }'
```

**Response:**

```json
{
  "id": "connection-uuid",
  "user_id": "your-user-id",
  "connected_user_id": "e83ba6af-59de-45ac-bfbd-2dac7825f928",
  "status": "pending",
  "created_at": "2025-10-24T10:00:00Z",
  "updated_at": null
}
```

### Bước 3: Người nhận chấp nhận lời mời

```bash
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/connections/connection-uuid' \
  -H 'Authorization: Bearer RECEIVER_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "status": "accepted"
  }'
```

---

## 2. Flow Tạo Nhóm Chat và Chia Sẻ Sách

### Bước 1: Lấy danh sách bạn bè

```bash
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/connections?status=accepted' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

### Bước 2: Tạo nhóm chat với bạn bè

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Nhóm Đọc Sách Khoa Học",
    "is_group": true,
    "description": "Thảo luận về sách khoa học",
    "member_ids": [
      "friend-id-1",
      "friend-id-2",
      "friend-id-3"
    ]
  }'
```

### Bước 3: Chia sẻ sách trong nhóm

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/messages' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "content": "Mình vừa đọc xong cuốn này, rất hay!",
    "book_id": "9780134685991",
    "book_comment": "Cuốn Clean Code rất đáng đọc"
  }'
```

---

## 3. Flow Chat 1-1

### Bước 1: Tìm hoặc tạo cuộc trò chuyện trực tiếp

```bash
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/conversations/direct/friend-user-id' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

Endpoint này sẽ:

- Trả về cuộc hội thoại nếu đã tồn tại
- Tạo mới nếu chưa có

### Bước 2: Gửi tin nhắn

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/messages' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "content": "Chào bạn!"
  }'
```

### Bước 3: Lấy lịch sử tin nhắn

```bash
# Lấy 50 tin nhắn mới nhất
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/messages?limit=50' \
  -H 'Authorization: Bearer YOUR_TOKEN'

# Phân trang - lấy 50 tin nhắn trước message-id
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/messages?limit=50&before_id=message-id' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

---

## 4. Flow Quản Lý Nhóm

### Thêm thành viên vào nhóm

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/members' \
  -H 'Authorization: Bearer ADMIN_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "user_id": "new-member-id",
    "role": "member"
  }'
```

### Thăng cấp thành viên thành admin

```bash
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/members/member-id/role?role=admin' \
  -H 'Authorization: Bearer ADMIN_TOKEN'
```

### Xóa thành viên khỏi nhóm

```bash
curl -X 'DELETE' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/members/member-id' \
  -H 'Authorization: Bearer ADMIN_TOKEN'
```

### Cập nhật thông tin nhóm

```bash
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id' \
  -H 'Authorization: Bearer ADMIN_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Tên Nhóm Mới",
    "description": "Mô tả mới",
    "avatar_url": "https://example.com/new-avatar.jpg"
  }'
```

---

## 5. Flow WebSocket Real-Time Chat

### JavaScript Example

```javascript
// Kết nối WebSocket
const token = 'YOUR_JWT_TOKEN';
const conversationId = 'conversation-uuid';
const wsUrl = `ws://localhost:8000/api/v1/community/ws/${conversationId}?token=${token}`;

const socket = new WebSocket(wsUrl);

// Xử lý kết nối thành công
socket.onopen = () => {
  console.log('Connected to chat');
};

// Nhận tin nhắn real-time
socket.onmessage = (event) => {
  const data = JSON.parse(event.data);

  if (data.type === 'new_message') {
    // Tin nhắn mới từ Supabase Realtime
    console.log('New message:', data.data);
    displayMessage(data.data);
  } else if (data.type === 'echo') {
    console.log('Echo:', data.message);
  }
};

// Gửi tin nhắn
function sendMessage(content) {
  const message = JSON.stringify({
    content: content,
  });
  socket.send(message);
}

// Gửi tin nhắn kèm chia sẻ sách
function shareBook(content, bookId, comment) {
  const message = JSON.stringify({
    content: content,
    book_id: bookId,
    book_comment: comment,
  });
  socket.send(message);
}

// Ngắt kết nối
socket.onclose = (event) => {
  console.log('Disconnected:', event.code, event.reason);
};

// Xử lý lỗi
socket.onerror = (error) => {
  console.error('WebSocket error:', error);
};
```

---

## 6. Các Use Case Phổ Biến

### Use Case 1: Tìm và kết bạn với người dùng mới

```bash
# 1. Lấy gợi ý người dùng
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/users/suggested?limit=10' \
  -H 'Authorization: Bearer YOUR_TOKEN'

# 2. Xem chi tiết một người dùng
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/users/user-id' \
  -H 'Authorization: Bearer YOUR_TOKEN'

# 3. Gửi lời mời kết bạn
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/connections' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"connected_user_id": "user-id"}'
```

### Use Case 2: Kiểm tra trạng thái kết nối với người dùng

```bash
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/connections/with/user-id' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

Response sẽ cho biết:

- `null` - Chưa có kết nối
- Object với `status` - Có kết nối với trạng thái cụ thể

### Use Case 3: Quản lý lời mời kết bạn đã nhận

```bash
# Lấy tất cả lời mời đang chờ
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/connections?status=pending' \
  -H 'Authorization: Bearer YOUR_TOKEN'

# Chấp nhận lời mời
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/connections/connection-id' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"status": "accepted"}'

# Từ chối lời mời
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/connections/connection-id' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"status": "rejected"}'

# Chặn người dùng
curl -X 'PUT' \
  'http://localhost:8000/api/v1/community/connections/connection-id' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"status": "blocked"}'
```

### Use Case 4: Xem tất cả cuộc hội thoại với số tin nhắn chưa đọc

```bash
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/conversations' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

Response:

```json
[
  {
    "conversation": {
      "id": "conv-id",
      "name": "Nhóm Đọc Sách",
      "is_group": true,
      ...
    },
    "latest_message": {
      "id": "msg-id",
      "content": "Tin nhắn mới nhất",
      "sender_id": "user-id",
      "created_at": "2025-10-24T11:00:00Z"
    },
    "unread_count": 5
  }
]
```

### Use Case 5: Đánh dấu cuộc hội thoại là đã đọc

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations/conversation-id/read' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

Sau khi gọi endpoint này, `unread_count` sẽ reset về 0.

---

## 7. Error Handling

### Ví dụ xử lý lỗi trong JavaScript

```javascript
async function searchUsers(query) {
  try {
    const response = await fetch(
      `http://localhost:8000/api/v1/community/users/search?query=${query}`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to search users');
    }

    return await response.json();
  } catch (error) {
    console.error('Search error:', error.message);
    // Hiển thị thông báo lỗi cho người dùng
    showErrorNotification(error.message);
    return [];
  }
}
```

### Common Error Responses

```json
// 401 Unauthorized - Token không hợp lệ
{
  "detail": "Could not validate credentials"
}

// 404 Not Found - Không tìm thấy resource
{
  "detail": "User not found"
}

// 500 Internal Server Error
{
  "detail": "Failed to create connection: ..."
}
```

---

## 8. Best Practices

### 1. Caching

Cache danh sách bạn bè và conversations để giảm số lượng request:

```javascript
class ChatService {
  constructor() {
    this.connectionsCache = null;
    this.cacheExpiry = 5 * 60 * 1000; // 5 minutes
    this.lastFetch = 0;
  }

  async getConnections(forceRefresh = false) {
    const now = Date.now();

    if (
      !forceRefresh &&
      this.connectionsCache &&
      now - this.lastFetch < this.cacheExpiry
    ) {
      return this.connectionsCache;
    }

    const response = await fetch(
      '/api/v1/community/connections?status=accepted',
      {
        headers: { Authorization: `Bearer ${token}` },
      }
    );

    this.connectionsCache = await response.json();
    this.lastFetch = now;

    return this.connectionsCache;
  }
}
```

### 2. Pagination

Luôn sử dụng pagination khi tải tin nhắn:

```javascript
async function loadMoreMessages(conversationId, beforeId = null) {
  const url = beforeId
    ? `/api/v1/community/conversations/${conversationId}/messages?limit=50&before_id=${beforeId}`
    : `/api/v1/community/conversations/${conversationId}/messages?limit=50`;

  const response = await fetch(url, {
    headers: { Authorization: `Bearer ${token}` },
  });

  return await response.json();
}
```

### 3. Real-time với Reconnection

Tự động kết nối lại khi WebSocket bị ngắt:

```javascript
class WebSocketManager {
  constructor(conversationId, token) {
    this.conversationId = conversationId;
    this.token = token;
    this.reconnectDelay = 1000;
    this.maxReconnectDelay = 30000;
    this.connect();
  }

  connect() {
    const wsUrl = `ws://localhost:8000/api/v1/community/ws/${this.conversationId}?token=${this.token}`;
    this.socket = new WebSocket(wsUrl);

    this.socket.onopen = () => {
      console.log('Connected');
      this.reconnectDelay = 1000; // Reset delay
    };

    this.socket.onclose = () => {
      console.log('Disconnected, reconnecting...');
      setTimeout(() => this.connect(), this.reconnectDelay);
      this.reconnectDelay = Math.min(
        this.reconnectDelay * 2,
        this.maxReconnectDelay
      );
    };

    this.socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      this.handleMessage(data);
    };
  }

  handleMessage(data) {
    // Xử lý tin nhắn
  }
}
```

---

## 9. Testing với Postman

### Import Collection

Tạo Postman Collection với các request sau:

1. **Environment Variables:**

   - `base_url`: `http://localhost:8000/api/v1/community`
   - `token`: Your JWT token

2. **Pre-request Script** (cho tất cả requests):

   ```javascript
   pm.request.headers.add({
     key: 'Authorization',
     value: 'Bearer ' + pm.environment.get('token'),
   });
   ```

3. **Test Scripts** example:

   ```javascript
   pm.test('Status code is 200', function () {
     pm.response.to.have.status(200);
   });

   pm.test('Response has data', function () {
     var jsonData = pm.response.json();
     pm.expect(jsonData).to.be.an('array');
   });
   ```

---

## Kết Luận

Tài liệu này cung cấp các ví dụ thực tế để giúp bạn tích hợp API Chat Cộng Đồng vào ứng dụng của mình. Để biết thêm chi tiết về từng endpoint, vui lòng tham khảo [API Documentation](chat_community_api_guide.md).
