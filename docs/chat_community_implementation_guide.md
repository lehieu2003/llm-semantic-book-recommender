# Triển Khai Tính Năng Chat Cộng Đồng

Tài liệu này hướng dẫn cách triển khai và sử dụng tính năng chat cộng đồng trong Smart Book Recommendation System, cho phép người dùng trò chuyện, chia sẻ sách và tạo các câu lạc bộ đọc sách.

## Tổng quan

Tính năng Chat Cộng đồng bao gồm các chức năng sau:

- **Kết nối người dùng**: Người dùng có thể kết nối với nhau (tương tự "kết bạn")
- **Chat 1-1**: Trò chuyện riêng tư giữa hai người dùng
- **Chat nhóm**: Trò chuyện giữa nhiều người dùng trong một nhóm
- **Chia sẻ sách**: Người dùng có thể chia sẻ sách từ thư viện trong các cuộc trò chuyện
- **Câu lạc bộ đọc sách**: Nhóm đặc biệt tập trung vào việc đọc và thảo luận về sách cụ thể

## Cấu Trúc Cơ Sở Dữ Liệu

Tính năng này sử dụng các bảng mới trong cơ sở dữ liệu PostgreSQL:

- `user_connections`: Lưu trữ kết nối/bạn bè giữa người dùng
- `chat_conversations`: Lưu trữ các cuộc trò chuyện (1-1 hoặc nhóm)
- `conversation_members`: Lưu trữ thành viên của mỗi cuộc trò chuyện
- `chat_messages`: Lưu trữ tin nhắn trong cuộc trò chuyện
- `book_shares`: Lưu trữ sách được chia sẻ trong tin nhắn
- `reading_club_books`: Lưu trữ sách trong các câu lạc bộ đọc sách

## Thiết Lập Môi Trường

### 1. Cập nhật biến môi trường

Thêm thông tin Supabase vào file .env:

```env
SUPABASE_URL=your-supabase-url
SUPABASE_KEY=your-supabase-key
```

### 2. Cài đặt gói phụ thuộc mới

Thêm vào `requirements.txt`:

```
supabase>=1.0.3
websockets>=11.0.3
```

Và cài đặt:

````bash
pip install -r requirements.txt
## API Endpoints

### Kết nối người dùng
- `POST /api/v1/community/connections`: Tạo yêu cầu kết nối
- `PUT /api/v1/community/connections/{connection_id}`: Cập nhật trạng thái kết nối
- `GET /api/v1/community/connections`: Lấy tất cả kết nối
- `GET /api/v1/community/connections/with/{user_id}`: Kiểm tra trạng thái kết nối với người dùng cụ thể

### Cuộc trò chuyện
- `POST /api/v1/community/conversations`: Tạo cuộc trò chuyện mới
- `GET /api/v1/community/conversations/{conversation_id}`: Lấy thông tin cuộc trò chuyện
- `GET /api/v1/community/conversations/direct/{user_id}`: Lấy hoặc tạo cuộc trò chuyện trực tiếp với người dùng
- `GET /api/v1/community/conversations`: Lấy tất cả cuộc trò chuyện của người dùng hiện tại
- `PUT /api/v1/community/conversations/{conversation_id}`: Cập nhật thông tin cuộc trò chuyện

### Tin nhắn
- `POST /api/v1/community/conversations/{conversation_id}/messages`: Tạo tin nhắn mới
- `GET /api/v1/community/conversations/{conversation_id}/messages`: Lấy tin nhắn trong cuộc trò chuyện
- `PUT /api/v1/community/messages/{message_id}`: Cập nhật tin nhắn
- `DELETE /api/v1/community/messages/{message_id}`: Xóa tin nhắn

### WebSocket
- `WebSocket /api/v1/community/ws/{conversation_id}`: Kết nối WebSocket cho chat realtime

## Tích Hợp với Hệ Thống Hiện Tại

Hệ thống chat cộng đồng được thiết kế để bổ sung cho hệ thống gợi ý sách hiện có:

1. **Các API endpoints mới** truy cập qua `/api/v1/community/`
2. **WebSocket cho chat thời gian thực** tại `/api/v1/community/ws/{conversation_id}`
3. **Tích hợp Supabase Realtime** cho trải nghiệm chat mượt mà

## Tính Năng Chính

1. **Kết nối người dùng**
   - Gửi/chấp nhận/từ chối lời mời kết nối
   - Quản lý danh sách bạn bè

2. **Chat 1-1 và nhóm**
   - Chat riêng tư giữa hai người dùng
   - Chat nhóm với nhiều thành viên
   - Hỗ trợ real-time qua WebSocket

3. **Chia sẻ sách**
   - Chia sẻ sách trong chat kèm theo bình luận
   - Xem sách được chia sẻ trong tin nhắn

4. **Câu lạc bộ đọc sách**
   - Tạo và quản lý CLB đọc sách
   - Thêm sách với lịch trình đọc
   - Thảo luận về sách trong nhóm

## API Endpoints

### User Connections (Kết nối người dùng)

- `POST /api/v1/community/connections` - Tạo yêu cầu kết nối
- `PUT /api/v1/community/connections/{connection_id}` - Cập nhật trạng thái kết nối
- `GET /api/v1/community/connections` - Lấy tất cả kết nối
- `GET /api/v1/community/connections/with/{user_id}` - Kiểm tra kết nối với người dùng cụ thể

### Conversations (Cuộc trò chuyện)

- `POST /api/v1/community/conversations` - Tạo cuộc trò chuyện mới
- `GET /api/v1/community/conversations/{conversation_id}` - Lấy thông tin cuộc trò chuyện
- `GET /api/v1/community/conversations/direct/{user_id}` - Lấy hoặc tạo cuộc trò chuyện trực tiếp với người dùng
- `GET /api/v1/community/conversations` - Lấy tất cả cuộc trò chuyện của người dùng
- `PUT /api/v1/community/conversations/{conversation_id}` - Cập nhật thông tin cuộc trò chuyện
- `POST /api/v1/community/conversations/{conversation_id}/members` - Thêm thành viên vào cuộc trò chuyện
- `DELETE /api/v1/community/conversations/{conversation_id}/members/{user_id}` - Xóa thành viên khỏi cuộc trò chuyện
- `PUT /api/v1/community/conversations/{conversation_id}/members/{user_id}/role` - Cập nhật vai trò thành viên
- `POST /api/v1/community/conversations/{conversation_id}/read` - Đánh dấu cuộc trò chuyện là đã đọc

### Messages (Tin nhắn)

- `POST /api/v1/community/conversations/{conversation_id}/messages` - Tạo tin nhắn mới
- `GET /api/v1/community/conversations/{conversation_id}/messages` - Lấy tin nhắn trong cuộc trò chuyện
- `PUT /api/v1/community/messages/{message_id}` - Cập nhật tin nhắn
- `DELETE /api/v1/community/messages/{message_id}` - Xóa tin nhắn

### Reading Clubs (Câu lạc bộ đọc sách)

- `POST /api/v1/community/clubs/{club_id}/books` - Thêm sách vào CLB đọc sách
- `PUT /api/v1/community/clubs/books/{club_book_id}` - Cập nhật thông tin sách trong CLB
- `GET /api/v1/community/clubs/{club_id}/books` - Lấy danh sách sách trong CLB
- `GET /api/v1/community/clubs` - Lấy tất cả CLB của người dùng

## WebSocket cho Chat Realtime

Hệ thống sử dụng WebSocket để cung cấp trải nghiệm chat thời gian thực. Khi người dùng kết nối đến endpoint WebSocket, họ sẽ nhận được tin nhắn mới ngay lập tức.

```javascript
// Kết nối WebSocket
const token = localStorage.getItem('access_token');
const ws = new WebSocket(`ws://your-domain.com/api/v1/community/ws/${conversationId}?token=${token}`);

// Xử lý sự kiện
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'message') {
    // Xử lý tin nhắn mới
    addMessageToUI(data.data);
  }
};

// Gửi tin nhắn
ws.send(JSON.stringify({
  content: 'Xin chào!',
  book_id: null,  // Thêm ID sách nếu chia sẻ sách
  book_comment: null  // Bình luận về sách nếu chia sẻ
}));
````

## Tích hợp Supabase Realtime

Hệ thống cũng hỗ trợ Supabase Realtime cho các thông báo sự kiện. Dữ liệu thời gian thực giúp tạo trải nghiệm chat mượt mà hơn.

## Mở rộng hệ thống gợi ý

Tính năng Chat Cộng đồng được thiết kế để mở rộng khả năng của hệ thống gợi ý sách:

### Gợi ý dựa trên mạng xã hội

```python
def get_friend_recommendations(user_id):
    """Lấy sách được đọc bởi bạn bè của người dùng"""
    # Lấy tất cả kết nối
    connections = get_accepted_connections(user_id)
    friend_ids = [conn.connected_user_id for conn in connections]

    # Lấy sách mà bạn bè đã đọc/đánh giá cao
    friend_books = get_highly_rated_books_by_users(friend_ids)

    # Lọc ra sách người dùng chưa đọc
    recommendations = filter_unread_books(user_id, friend_books)
    return recommendations
```

## Phát Triển Trong Tương Lai

1. **Tạo ra các recommendation endpoint nâng cao** kết hợp dữ liệu xã hội.

2. **Tích hợp mạng xã hội phổ biến** để mời bạn bè tham gia nền tảng.

3. **Thêm các tính năng để hỗ trợ cộng đồng** như sự kiện đọc sách, thách thức đọc, v.v.

4. **Cải thiện tương tác với sách trong chat** như trích dẫn, dẫn link đến trang cụ thể, v.v.
