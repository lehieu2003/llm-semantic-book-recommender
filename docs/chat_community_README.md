# API Chat Cộng Đồng - Tổng Quan

## Giới Thiệu

Hệ thống **Chat Cộng Đồng** là một phần của Smart Book Recommendation System, cho phép người dùng:

- 🔍 **Tìm kiếm người dùng** - Tìm bạn bè theo tên, email
- 👥 **Kết nối với người dùng** - Gửi/nhận lời mời kết bạn
- 💬 **Chat 1-1 và nhóm** - Trò chuyện riêng tư hoặc trong nhóm
- 📚 **Chia sẻ sách** - Chia sẻ và thảo luận về sách
- ⚡ **Real-time messaging** - Tin nhắn tức thì qua WebSocket

## Tài Liệu

### 📖 [API Documentation](chat_community_api_guide.md)

Tài liệu chi tiết về tất cả endpoints, request/response formats, và error codes.

**Nội dung:**

- Tìm kiếm và khám phá người dùng
- Quản lý kết nối (kết bạn)
- Quản lý cuộc hội thoại
- Quản lý tin nhắn
- WebSocket real-time chat
- Error handling

### 💡 [API Examples](chat_community_api_examples.md)

Các ví dụ thực tế về cách sử dụng API với curl, JavaScript.

**Nội dung:**

- Flow tìm kiếm và kết bạn
- Flow tạo nhóm chat
- Flow chat 1-1
- WebSocket integration
- Best practices
- Error handling

### 🚀 [Implementation Guide](chat_community_implementation_guide.md)

Hướng dẫn thiết lập và triển khai hệ thống.

**Nội dung:**

- Cấu trúc cơ sở dữ liệu
- Thiết lập môi trường
- Cấu hình Supabase Realtime
- Tích hợp với hệ thống hiện tại

## Quick Start

### 1. Tìm Kiếm Người Dùng

```bash
curl -X 'GET' \
  'http://localhost:8000/api/v1/community/users/search?query=john' \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

### 2. Gửi Lời Mời Kết Bạn

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/connections' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"connected_user_id": "user-uuid"}'
```

### 3. Tạo Cuộc Hội Thoại

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "Nhóm Đọc Sách",
    "is_group": true,
    "member_ids": ["friend-id-1", "friend-id-2"]
  }'
```

### 4. Gửi Tin Nhắn

```bash
curl -X 'POST' \
  'http://localhost:8000/api/v1/community/conversations/conv-id/messages' \
  -H 'Authorization: Bearer YOUR_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{"content": "Xin chào!"}'
```

### 5. WebSocket Real-Time

```javascript
const ws = new WebSocket(
  `ws://localhost:8000/api/v1/community/ws/conv-id?token=YOUR_TOKEN`
);

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('New message:', data);
};

ws.send(JSON.stringify({ content: 'Hello!' }));
```

## API Endpoints Tổng Hợp

### Tìm Kiếm & Khám Phá

| Method | Endpoint           | Mô tả                    |
| ------ | ------------------ | ------------------------ |
| GET    | `/users/search`    | Tìm kiếm người dùng      |
| GET    | `/users/suggested` | Gợi ý người dùng kết nối |
| GET    | `/users/{user_id}` | Chi tiết người dùng      |

### Kết Nối

| Method | Endpoint                      | Mô tả                       |
| ------ | ----------------------------- | --------------------------- |
| POST   | `/connections`                | Tạo lời mời kết nối         |
| PUT    | `/connections/{id}`           | Cập nhật trạng thái kết nối |
| GET    | `/connections`                | Lấy danh sách kết nối       |
| GET    | `/connections/with/{user_id}` | Kiểm tra kết nối với user   |

### Cuộc Hội Thoại

| Method | Endpoint                                     | Mô tả                     |
| ------ | -------------------------------------------- | ------------------------- |
| POST   | `/conversations`                             | Tạo cuộc hội thoại        |
| GET    | `/conversations`                             | Lấy tất cả cuộc hội thoại |
| GET    | `/conversations/{id}`                        | Chi tiết cuộc hội thoại   |
| GET    | `/conversations/direct/{user_id}`            | Lấy/tạo chat 1-1          |
| PUT    | `/conversations/{id}`                        | Cập nhật cuộc hội thoại   |
| POST   | `/conversations/{id}/members`                | Thêm thành viên           |
| DELETE | `/conversations/{id}/members/{user_id}`      | Xóa thành viên            |
| PUT    | `/conversations/{id}/members/{user_id}/role` | Cập nhật vai trò          |
| POST   | `/conversations/{id}/read`                   | Đánh dấu đã đọc           |

### Tin Nhắn

| Method | Endpoint                       | Mô tả        |
| ------ | ------------------------------ | ------------ |
| POST   | `/conversations/{id}/messages` | Gửi tin nhắn |
| GET    | `/conversations/{id}/messages` | Lấy tin nhắn |
| PUT    | `/messages/{id}`               | Sửa tin nhắn |
| DELETE | `/messages/{id}`               | Xóa tin nhắn |

### WebSocket

| Type | Endpoint                | Mô tả                     |
| ---- | ----------------------- | ------------------------- |
| WS   | `/ws/{conversation_id}` | Real-time chat connection |

## Authentication

Tất cả endpoints yêu cầu JWT token trong header:

```
Authorization: Bearer <your_jwt_token>
```

## Response Formats

### Success Response

```json
{
  "id": "uuid",
  "field": "value",
  ...
}
```

### Error Response

```json
{
  "detail": "Error message"
}
```

## Status Codes

| Code | Ý nghĩa                                            |
| ---- | -------------------------------------------------- |
| 200  | OK - Request thành công                            |
| 201  | Created - Tạo resource thành công                  |
| 204  | No Content - Request thành công, không có nội dung |
| 400  | Bad Request - Request không hợp lệ                 |
| 401  | Unauthorized - Token không hợp lệ                  |
| 403  | Forbidden - Không có quyền truy cập                |
| 404  | Not Found - Không tìm thấy resource                |
| 500  | Internal Server Error - Lỗi server                 |

## Testing

### Swagger UI

Truy cập interactive API documentation:

```
http://localhost:8000/docs
```

### ReDoc

Alternative API documentation:

```
http://localhost:8000/redoc
```

### Test WebSocket

```bash
# Test kết nối Supabase Realtime
curl http://localhost:8000/api/v1/community/realtime/test
```

## Các Tính Năng Nổi Bật

### 1. Tìm Kiếm Thông Minh

- Tìm theo username, email, hoặc tên đầy đủ
- Hiển thị trạng thái kết nối với mỗi người dùng
- Phân trang hỗ trợ

### 2. Quản Lý Kết Nối

- Gửi/nhận lời mời kết bạn
- Chấp nhận/từ chối/chặn người dùng
- Theo dõi trạng thái kết nối

### 3. Chat Linh Hoạt

- Chat 1-1 tự động tạo
- Nhóm chat với phân quyền admin/member
- Chia sẻ sách trong chat

### 4. Real-Time

- WebSocket cho tin nhắn tức thì
- Supabase Realtime integration
- Tự động sync tin nhắn

### 5. Phân Trang & Performance

- Pagination cho tin nhắn
- Lazy loading
- Efficient database queries

## Database Schema

### Tables

- `user_connections` - Kết nối giữa người dùng
- `chat_conversations` - Cuộc hội thoại
- `conversation_members` - Thành viên cuộc hội thoại
- `chat_messages` - Tin nhắn
- `book_shares` - Sách được chia sẻ

Xem chi tiết trong [Implementation Guide](chat_community_implementation_guide.md).

## Technology Stack

- **Backend**: FastAPI (Python)
- **Database**: PostgreSQL
- **Real-time**: Supabase Realtime + WebSocket
- **ORM**: SQLAlchemy
- **Validation**: Pydantic

## Support

Nếu gặp vấn đề hoặc cần hỗ trợ:

1. Kiểm tra [API Documentation](chat_community_api_guide.md)
2. Xem [Examples](chat_community_api_examples.md)
3. Tạo issue trên GitHub repository

## License

Tài liệu này là một phần của Smart Book Recommendation System.

---

**Happy Coding! 🚀📚**
