# API Documentation - Hệ Thống Chat Cộng Đồng

## Tổng Quan

Tài liệu này mô tả chi tiết API của hệ thống **Chat Cộng Đồng** trong Smart Book Recommendation System. Hệ thống cho phép người dùng kết nối, trò chuyện và chia sẻ sách với nhau trong thời gian thực.

### Base URL

```
http://localhost:8000/api/v1/community
```

### Authentication

Tất cả endpoints yêu cầu JWT token trong header:

```
Authorization: Bearer <your_jwt_token>
```

### Các Tính Năng Chính

1. **Tìm kiếm và khám phá người dùng** - Tìm kiếm người dùng theo tên, email
2. **Quản lý kết nối người dùng** - Gửi/nhận lời mời kết bạn
3. **Chat 1-1** - Trò chuyện riêng tư giữa hai người dùng
4. **Chat nhóm** - Trò chuyện với nhiều người trong một nhóm
5. **Chia sẻ sách** - Chia sẻ sách kèm bình luận trong chat
6. **Real-time messaging** - Tin nhắn tức thì qua WebSocket

---

## 1. Tìm Kiếm và Khám Phá Người Dùng (User Discovery)

### 1.1. Tìm Kiếm Người Dùng

Tìm kiếm người dùng theo username, email hoặc tên đầy đủ.

**Endpoint:** `GET /users/search`

**Query Parameters:**

- `query` (optional) - Từ khóa tìm kiếm (tìm trong username, email, full_name)
- `limit` (optional, default: 20, max: 100) - Số lượng kết quả tối đa
- `offset` (optional, default: 0) - Vị trí bắt đầu cho phân trang

**Ví dụ:**

```
# Tìm tất cả người dùng
GET /users/search?limit=10

# Tìm theo tên
GET /users/search?query=john&limit=20

# Phân trang
GET /users/search?query=nguyen&limit=10&offset=10
```

**Response:** Status `200 OK`

```json
[
  {
    "id": "user-uuid-1",
    "username": "john_doe",
    "email": "john@example.com",
    "full_name": "John Doe",
    "avatar_url": "https://example.com/avatar.jpg",
    "created_at": "2025-10-20T10:00:00Z",
    "connection_status": "accepted",
    "connection_id": "connection-uuid",
    "is_request_sender": true
  },
  {
    "id": "user-uuid-2",
    "username": "jane_smith",
    "email": "jane@example.com",
    "full_name": "Jane Smith",
    "avatar_url": null,
    "created_at": "2025-10-21T10:00:00Z",
    "connection_status": null,
    "connection_id": null,
    "is_request_sender": null
  }
]
```

**Trường connection_status có thể có các giá trị:**

- `null` - Chưa có kết nối
- `pending` - Đang chờ chấp nhận
- `accepted` - Đã kết bạn
- `rejected` - Đã từ chối
- `blocked` - Đã chặn

**Trường is_request_sender:**

- `true` - Bạn là người gửi lời mời kết nối
- `false` - Người kia gửi lời mời cho bạn
- `null` - Chưa có kết nối

### 1.2. Gợi Ý Người Dùng Kết Nối

Lấy danh sách người dùng được gợi ý để kết bạn (những người chưa kết nối).

**Endpoint:** `GET /users/suggested`

**Query Parameters:**

- `limit` (optional, default: 10, max: 50) - Số lượng gợi ý

**Response:** Status `200 OK`

```json
[
  {
    "id": "user-uuid-1",
    "username": "alex_brown",
    "email": "alex@example.com",
    "full_name": "Alex Brown",
    "avatar_url": "https://example.com/avatar2.jpg",
    "created_at": "2025-10-22T10:00:00Z"
  }
]
```

### 1.3. Xem Chi Tiết Người Dùng

Lấy thông tin chi tiết của một người dùng cụ thể.

**Endpoint:** `GET /users/{user_id}`

**Response:** Status `200 OK`

```json
{
  "id": "user-uuid",
  "username": "john_doe",
  "email": "john@example.com",
  "full_name": "John Doe",
  "avatar_url": "https://example.com/avatar.jpg",
  "created_at": "2025-10-20T10:00:00Z",
  "last_login": "2025-10-24T09:30:00Z"
}
```

---

## 2. Quản Lý Kết Nối (User Connections)

### 2.1. Tạo Yêu Cầu Kết Nối

Gửi lời mời kết bạn đến người dùng khác.

**Endpoint:** `POST /connections`

**Request Body:**

```json
{
  "connected_user_id": "uuid-of-target-user"
}
```

**Response:** Status `201 Created`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "your-user-id",
  "connected_user_id": "target-user-id",
  "status": "pending",
  "created_at": "2025-10-24T10:00:00Z",
  "updated_at": null
}
```

**Các trạng thái kết nối:**

- `pending` - Đang chờ chấp nhận
- `accepted` - Đã chấp nhận (kết bạn thành công)
- `rejected` - Đã từ chối
- `blocked` - Đã chặn

### 1.2. Cập Nhật Trạng Thái Kết Nối

Chấp nhận, từ chối hoặc chặn một lời mời kết nối.

**Endpoint:** `PUT /connections/{connection_id}`

**Request Body:**

```json
{
  "status": "accepted"
}
```

_Giá trị hợp lệ:_ `accepted`, `rejected`, `blocked`

**Response:** Status `200 OK`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "requester-user-id",
  "connected_user_id": "your-user-id",
  "status": "accepted",
  "created_at": "2025-10-24T10:00:00Z",
  "updated_at": "2025-10-24T10:05:00Z"
}
```

### 1.3. Lấy Danh Sách Kết Nối

Lấy tất cả kết nối của người dùng hiện tại.

**Endpoint:** `GET /connections`

**Query Parameters:**

- `status` (optional) - Lọc theo trạng thái: `pending`, `accepted`, `rejected`, `blocked`

**Ví dụ:**

```
GET /connections?status=accepted
```

**Response:** Status `200 OK`

```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "user_id": "user-id-1",
    "connected_user_id": "user-id-2",
    "status": "accepted",
    "created_at": "2025-10-24T10:00:00Z",
    "updated_at": "2025-10-24T10:05:00Z"
  }
]
```

### 1.4. Kiểm Tra Kết Nối Với Người Dùng Cụ Thể

Kiểm tra trạng thái kết nối giữa bạn và người dùng khác.

**Endpoint:** `GET /connections/with/{user_id}`

**Response:** Status `200 OK`

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "user_id": "your-user-id",
  "connected_user_id": "target-user-id",
  "status": "accepted",
  "created_at": "2025-10-24T10:00:00Z",
  "updated_at": "2025-10-24T10:05:00Z"
}
```

_Nếu không có kết nối:_ `null`

---

## 2. Quản Lý Cuộc Hội Thoại (Conversations)

### 2.1. Tạo Cuộc Hội Thoại Mới

Tạo cuộc trò chuyện mới (1-1 hoặc nhóm).

**Endpoint:** `POST /conversations`

**Request Body - Chat 1-1:**

```json
{
  "is_group": false,
  "member_ids": ["target-user-uuid"]
}
```

**Request Body - Chat Nhóm:**

```json
{
  "name": "Nhóm Đọc Sách Khoa Học",
  "is_group": true,
  "description": "Nhóm thảo luận về các cuốn sách khoa học",
  "avatar_url": "https://example.com/avatar.jpg",
  "member_ids": ["user-uuid-1", "user-uuid-2", "user-uuid-3"]
}
```

**Response:** Status `201 Created`

```json
{
  "id": "conversation-uuid",
  "name": "Nhóm Đọc Sách Khoa Học",
  "is_group": true,
  "created_by": "your-user-id",
  "description": "Nhóm thảo luận về các cuốn sách khoa học",
  "avatar_url": "https://example.com/avatar.jpg",
  "created_at": "2025-10-24T10:00:00Z",
  "updated_at": null,
  "members": [
    {
      "id": "member-uuid-1",
      "conversation_id": "conversation-uuid",
      "user_id": "your-user-id",
      "role": "admin",
      "joined_at": "2025-10-24T10:00:00Z",
      "last_read_at": null
    }
  ]
}
```

### 2.2. Lấy Thông Tin Cuộc Hội Thoại

**Endpoint:** `GET /conversations/{conversation_id}`

**Response:** Status `200 OK` - Trả về object tương tự như khi tạo conversation.

### 2.3. Lấy Hoặc Tạo Chat Trực Tiếp

Lấy cuộc trò chuyện 1-1 hiện có hoặc tự động tạo mới nếu chưa có.

**Endpoint:** `GET /conversations/direct/{user_id}`

**Response:** Status `200 OK` - Trả về conversation object.

### 2.4. Lấy Tất Cả Cuộc Hội Thoại

Lấy danh sách tất cả cuộc trò chuyện của user, kèm tin nhắn mới nhất và số tin nhắn chưa đọc.

**Endpoint:** `GET /conversations`

**Response:** Status `200 OK`

```json
[
  {
    "conversation": {
      "id": "conversation-uuid",
      "name": "Nhóm Đọc Sách",
      "is_group": true,
      "avatar_url": "https://example.com/avatar.jpg",
      "created_by": "user-uuid",
      "created_at": "2025-10-24T10:00:00Z"
    },
    "last_message": {
      "id": "message-uuid",
      "content": "Cuốn này hay lắm!",
      "sender_id": "user-uuid",
      "created_at": "2025-10-24T11:00:00Z"
    },
    "unread_count": 5
  }
]
```

### 2.5. Cập Nhật Thông Tin Cuộc Hội Thoại

Cập nhật tên, mô tả hoặc avatar của nhóm (chỉ admin).

**Endpoint:** `PUT /conversations/{conversation_id}`

**Request Body:**

```json
{
  "name": "Tên Nhóm Mới",
  "description": "Mô tả mới",
  "avatar_url": "https://example.com/new-avatar.jpg"
}
```

**Response:** Status `200 OK` - Trả về conversation đã cập nhật.

### 2.6. Thêm Thành Viên Vào Cuộc Hội Thoại

Thêm người dùng mới vào nhóm (chỉ admin).

**Endpoint:** `POST /conversations/{conversation_id}/members`

**Request Body:**

```json
{
  "user_id": "new-user-uuid",
  "role": "member"
}
```

_Vai trò hợp lệ:_ `admin`, `member`

**Response:** Status `201 Created`

```json
{
  "id": "member-uuid",
  "conversation_id": "conversation-uuid",
  "user_id": "new-user-uuid",
  "role": "member",
  "joined_at": "2025-10-24T12:00:00Z",
  "last_read_at": null
}
```

### 2.7. Xóa Thành Viên Khỏi Cuộc Hội Thoại

Xóa thành viên khỏi nhóm. Admin có thể xóa bất kỳ ai, thành viên thường chỉ có thể rời nhóm.

**Endpoint:** `DELETE /conversations/{conversation_id}/members/{user_id}`

**Response:** Status `204 No Content`

### 2.8. Cập Nhật Vai Trò Thành Viên

Thay đổi vai trò của thành viên (chỉ admin).

**Endpoint:** `PUT /conversations/{conversation_id}/members/{user_id}/role`

**Query Parameters:**

- `role` (required) - `admin` hoặc `member`

**Ví dụ:**

```
PUT /conversations/{id}/members/{user_id}/role?role=admin
```

**Response:** Status `200 OK` - Trả về member object đã cập nhật.

### 2.9. Đánh Dấu Cuộc Hội Thoại Đã Đọc

Đánh dấu tất cả tin nhắn trong cuộc hội thoại là đã đọc.

**Endpoint:** `POST /conversations/{conversation_id}/read`

**Response:** Status `204 No Content`

---

## 3. Quản Lý Tin Nhắn (Messages)

### 3.1. Tạo Tin Nhắn Mới

**Endpoint:** `POST /conversations/{conversation_id}/messages`

**Request Body - Tin nhắn thường:**

```json
{
  "content": "Xin chào mọi người!"
}
```

**Request Body - Tin nhắn kèm chia sẻ sách:**

```json
{
  "content": "Mình vừa đọc xong cuốn này, rất hay!",
  "book_id": "9780134685991",
  "book_comment": "Cuốn sách tuyệt vời về lập trình!"
}
```

**Response:** Status `201 Created`

```json
{
  "id": "message-uuid",
  "conversation_id": "conversation-uuid",
  "sender_id": "your-user-id",
  "content": "Xin chào mọi người!",
  "is_edited": false,
  "is_deleted": false,
  "created_at": "2025-10-24T13:00:00Z",
  "updated_at": null,
  "shared_book": null
}
```

### 3.2. Lấy Tin Nhắn Trong Cuộc Hội Thoại

**Endpoint:** `GET /conversations/{conversation_id}/messages`

**Query Parameters:**

- `limit` (optional, default: 50, max: 100) - Số lượng tin nhắn cần lấy
- `before_id` (optional) - UUID của tin nhắn, dùng để phân trang

**Ví dụ phân trang:**

```
# Lấy 20 tin nhắn mới nhất
GET /conversations/{id}/messages?limit=20

# Lấy 20 tin nhắn tiếp theo (cũ hơn)
GET /conversations/{id}/messages?limit=20&before_id={last_message_id}
```

**Response:** Status `200 OK`

```json
[
  {
    "id": "message-uuid-1",
    "conversation_id": "conversation-uuid",
    "sender_id": "user-uuid-1",
    "content": "Tin nhắn mới nhất",
    "is_edited": false,
    "is_deleted": false,
    "created_at": "2025-10-24T13:05:00Z",
    "updated_at": null,
    "shared_book": null
  }
]
```

_Lưu ý: Tin nhắn được sắp xếp từ mới đến cũ._

### 3.3. Cập Nhật Tin Nhắn

Chỉnh sửa nội dung tin nhắn (chỉ người gửi).

**Endpoint:** `PUT /messages/{message_id}`

**Request Body:**

```json
{
  "content": "Nội dung đã được chỉnh sửa",
  "is_edited": true
}
```

**Response:** Status `200 OK` - Trả về message đã cập nhật.

### 3.4. Xóa Tin Nhắn

Xóa tin nhắn (soft delete - chỉ người gửi). Tin nhắn sẽ được đánh dấu `is_deleted = true`.

**Endpoint:** `DELETE /messages/{message_id}`

**Response:** Status `204 No Content`

---

## 4. WebSocket Real-Time Chat

### 4.1. Kết Nối WebSocket

**Endpoint:** `WebSocket /ws/{conversation_id}`

**Query Parameters:**

- `token` (required) - JWT authentication token

### 4.2. Ví Dụ Kết Nối Từ JavaScript

```javascript
// Lấy token và tạo kết nối
const token = localStorage.getItem('access_token');
const conversationId = 'your-conversation-uuid';
const wsUrl = `ws://localhost:8000/api/v1/community/ws/${conversationId}?token=${token}`;

const socket = new WebSocket(wsUrl);

// Xử lý khi kết nối thành công
socket.onopen = () => {
  console.log('WebSocket connected');
};

// Xử lý khi nhận tin nhắn
socket.onmessage = (event) => {
  const data = JSON.parse(event.data);

  if (data.type === 'new_message') {
    // Tin nhắn mới từ Supabase Realtime
    console.log('New message:', data.data);
    addMessageToUI(data.data);
  } else if (data.type === 'echo') {
    // Echo từ server
    console.log('Echo:', data.message);
  }
};

// Xử lý lỗi
socket.onerror = (error) => {
  console.error('WebSocket error:', error);
};

// Xử lý khi ngắt kết nối
socket.onclose = (event) => {
  console.log('WebSocket closed:', event.code, event.reason);
};

// Gửi tin nhắn
function sendMessage(content, bookId = null, bookComment = null) {
  const message = JSON.stringify({
    content: content,
    book_id: bookId,
    book_comment: bookComment,
  });
  socket.send(message);
}

// Ví dụ sử dụng
sendMessage('Xin chào!');
sendMessage('Cuốn này hay lắm!', '9780134685991', 'Rất đáng đọc');
```

### 4.3. Các Loại Message Từ WebSocket

#### New Message (từ Supabase Realtime)

```json
{
  "type": "new_message",
  "data": {
    "id": "message-uuid",
    "sender_id": "user-uuid",
    "content": "Nội dung tin nhắn",
    "created_at": "2025-10-24T13:00:00Z",
    "is_edited": false,
    "shared_book": null
  }
}
```

#### Echo (phản hồi từ server)

```json
{
  "type": "echo",
  "message": "Received: ..."
}
```

### 4.4. WebSocket Error Codes

| Code | Mô tả                                                |
| ---- | ---------------------------------------------------- |
| 4000 | Invalid token - Token không hợp lệ                   |
| 4001 | User ID missing - Không tìm thấy user_id trong token |
| 4003 | Server error - Lỗi xử lý trên server                 |

---

## 5. Testing & Monitoring

### 5.1. Test Supabase Realtime Connection

**Endpoint:** `GET /realtime/test`

**Response:**

```json
{
  "status": "connected",
  "message": "Supabase Realtime is ready"
}
```

### 5.2. Gửi Tin Nhắn Qua Realtime (Testing Only)

Gửi tin nhắn trực tiếp qua Supabase Realtime mà không lưu vào database. Chỉ dùng để test.

**Endpoint:** `POST /conversations/{conversation_id}/messages/realtime`

**Request Body:**

```json
{
  "content": "Test message",
  "book_id": null,
  "book_comment": null
}
```

**Response:**

```json
{
  "success": true,
  "message": "Message sent via realtime",
  "data": {}
}
```

---

## 6. Error Responses

Tất cả endpoints đều trả về error theo format chuẩn:

```json
{
  "detail": "Error message here"
}
```

### Các HTTP Status Codes

| Code | Ý nghĩa                                                   |
| ---- | --------------------------------------------------------- |
| 200  | OK - Request thành công                                   |
| 201  | Created - Tạo resource thành công                         |
| 204  | No Content - Request thành công, không có nội dung trả về |
| 400  | Bad Request - Request không hợp lệ                        |
| 401  | Unauthorized - Thiếu hoặc sai authentication token        |
| 403  | Forbidden - Không có quyền truy cập resource              |
| 404  | Not Found - Không tìm thấy resource                       |
| 500  | Internal Server Error - Lỗi server                        |

---

## 7. Giới Hạn và Lưu Ý

### Rate Limiting

- Hiện tại chưa implement rate limiting
- Khuyến nghị: Không gửi quá 10 requests/giây

### Pagination

- Tin nhắn hỗ trợ phân trang với tham số `limit` và `before_id`
- Giới hạn tối đa: 100 tin nhắn mỗi request

### WebSocket

- Mỗi user chỉ nên duy trì 1 WebSocket connection cho mỗi conversation
- Connection timeout: 5 phút không hoạt động
- Maximum message size: 64KB

### Soft Delete

- Tin nhắn xóa sẽ được đánh dấu `is_deleted = true` chứ không xóa hoàn toàn
- Người dùng có thể xóa tin nhắn của mình trong vòng 24 giờ sau khi gửi

---

## 8. Ví Dụ Use Cases

### Use Case 1: Tạo Nhóm Chat Và Mời Bạn Bè

```javascript
// 1. Tạo nhóm chat
const createGroupResponse = await fetch('/api/v1/community/conversations', {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    name: 'Club Sách Trinh Thám',
    is_group: true,
    description: 'Đọc và thảo luận sách trinh thám',
    member_ids: ['friend-id-1', 'friend-id-2'],
  }),
});

const group = await createGroupResponse.json();
console.log('Group created:', group.id);

// 2. Gửi tin nhắn chào mừng
await fetch(`/api/v1/community/conversations/${group.id}/messages`, {
  method: 'POST',
  headers: {
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    content: 'Chào mừng mọi người đến với nhóm!',
  }),
});
```

### Use Case 2: Chia Sẻ Sách Trong Chat

```javascript
// Chia sẻ sách kèm bình luận
const shareBookResponse = await fetch(
  `/api/v1/community/conversations/${conversationId}/messages`,
  {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      content: 'Mình vừa đọc xong cuốn này, rất hay!',
      book_id: '9780134685991',
      book_comment:
        'Cuốn sách về Clean Code rất đáng đọc cho mọi lập trình viên',
    }),
  }
);

const message = await shareBookResponse.json();
console.log('Book shared:', message);
```

### Use Case 3: Real-Time Chat

```javascript
// Kết nối WebSocket
const ws = new WebSocket(
  `ws://localhost:8000/api/v1/community/ws/${conversationId}?token=${token}`
);

// Nhận tin nhắn real-time
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'new_message') {
    displayMessage(data.data);
  }
};

// Gửi tin nhắn
document.getElementById('sendBtn').onclick = () => {
  const content = document.getElementById('messageInput').value;
  ws.send(JSON.stringify({ content }));
};
```

---

## 9. Tài Nguyên Bổ Sung

### API Documentation

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Source Code

- Backend: `backend/app/api/endpoints/user_chats.py`
- Models: `backend/app/models/user_chat.py`
- Schemas: `backend/app/schemas/user_chat.py`
- Service: `backend/app/services/user_chat_service.py`

### Support

Nếu gặp vấn đề hoặc cần hỗ trợ, vui lòng tạo issue trên GitHub repository.
