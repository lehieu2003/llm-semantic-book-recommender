# Backend WebSocket API - Frontend Compatibility Updates

## Thay Đổi Chính

### 1. Supabase Realtime Broadcasting - QUAN TRỌNG!

**Vấn đề đã giải quyết:**

- ✅ Backend bây giờ **tự động broadcast** tất cả message events qua Supabase Realtime
- ✅ User A gửi message → Backend lưu DB → **Auto broadcast** → User B nhận được realtime
- ✅ Hỗ trợ **dual broadcasting**: WebSocket + Supabase Realtime đồng thời

**Events được broadcast qua Supabase Realtime:**

- `new_message` - Khi tạo message mới
- `update_message` - Khi chỉnh sửa message
- `delete_message` - Khi xóa message
- `typing` - Khi có typing indicators

### 2. Typing Indicators - Hỗ Trợ Đa Format

**Trước đây (Backend only):**

```json
{
  "type": "typing",
  "payload": {
    "is_typing": true
  }
}
```

**Bây giờ (Hỗ trợ cả hai format):**

**Format 1: Frontend Compatible (Khuyến nghị)**

```json
{
  "type": "broadcast",
  "event": "typing",
  "payload": {
    "user_id": "user_uuid",
    "username": "username",
    "conversation_id": "conv_id",
    "is_typing": true
  }
}
```

**Format 2: Alternative (Vẫn hỗ trợ)**

```json
{
  "type": "typing",
  "payload": {
    "is_typing": true
  }
}
```

### 2. Message Broadcasting

**Server Response Format (Tương thích Frontend):**

```json
{
  "type": "broadcast",
  "event": "typing",
  "payload": {
    "user_id": "user_uuid",
    "username": "username",
    "conversation_id": "conversation_uuid",
    "is_typing": true,
    "typing_users": ["user1_uuid", "user2_uuid"]
  }
}
```

### 3. Event Handling Logic

Backend bây giờ xử lý:

- `type: "broadcast", event: "typing"` → Typing indicator (Frontend format)
- `type: "typing"` → Typing indicator (Alternative format)
- `type: "broadcast", event: "new_message"` → New message
- `type: "broadcast", event: "update_message"` → Update message
- `type: "broadcast", event: "delete_message"` → Delete message

### 4. Code Changes

#### WebSocket Event Handler

```python
if event_type == "broadcast":
    event_name = data.get("event")
    # Handle typing as broadcast event (frontend compatibility)
    if event_name == "typing":
        await handle_typing_event(event_data, user_id, conversation_id)
    else:
        await handle_broadcast_event(event_name, event_data, user_id, conversation_id, db)
elif event_type == "typing":
    # Handle typing as direct type (alternative format)
    await handle_typing_event(event_data, user_id, conversation_id)
```

#### Typing Indicator Broadcast

```python
async def handle_typing_indicator(self, user_id: UUID, conversation_id: UUID, is_typing: bool, user_info: Dict[str, Any] = None):
    # Get user info for typing event (compatible with frontend format)
    user_presence = self.user_presence.get(conversation_id, {}).get(user_id, {})

    # Broadcast typing event in frontend compatible format
    typing_payload = {
        "user_id": str(user_id),
        "username": user_presence.get("username", "Unknown"),
        "conversation_id": str(conversation_id),
        "is_typing": is_typing,
        "typing_users": [str(uid) for uid in self.typing_users[conversation_id].keys()]
    }
    await self.broadcast_to_conversation("typing", typing_payload, conversation_id, exclude_user_id=user_id)
```

## Migration từ Frontend Supabase sang Backend WebSocket

### 1. Connection

**Trước:**

```javascript
const channel = supabase.channel(`conversation:${conversationId}`);
```

**Bây giờ:**

```javascript
const ws = new WebSocket(
  `ws://localhost:8000/api/v1/user-chats/ws/${conversationId}?token=${token}`
);
```

### 2. Typing Indicators

**Trước (Supabase):**

```javascript
channelRef.current.send({
  type: 'broadcast',
  event: 'typing',
  payload: { user_id, username, conversation_id, is_typing },
});
```

**Bây giờ (Backend WebSocket) - GIỐNG HỆT:**

```javascript
ws.send(
  JSON.stringify({
    type: 'broadcast',
    event: 'typing',
    payload: { user_id, username, conversation_id, is_typing },
  })
);
```

### 3. Message Broadcasting

**Trước:**

```javascript
await supabase.channel.send({
  type: 'broadcast',
  event: 'new_message',
  payload: { message },
});
```

**Bây giờ - GIỐNG HỆT:**

```javascript
ws.send(
  JSON.stringify({
    type: 'broadcast',
    event: 'new_message',
    payload: { message },
  })
);
```

## Tính Tương Thích

✅ **Hoàn toàn tương thích với Frontend hiện tại**
✅ **Giữ nguyên format message**
✅ **Channel naming convention: conversation:{id}**
✅ **Event types giống nhau**
✅ **Payload structure giống nhau**

## Lợi Ích

1. **Zero Migration:** Frontend không cần thay đổi code
2. **Flexible:** Hỗ trợ nhiều format
3. **Backward Compatible:** Vẫn hỗ trợ format cũ
4. **Dual Broadcasting:** WebSocket + Supabase Realtime đồng thời
5. **Real-time Guarantee:** Đảm bảo User B nhận được message từ User A
6. **Control:** Full control over message handling

## Architecture Flow

```
User A → Frontend A → API createMessage()
    ↓
Backend lưu vào Local DB
    ↓
Backend broadcasts đồng thời:
    ├── WebSocket (cho users đang kết nối trực tiếp)
    └── Supabase Realtime (cho frontend compatibility)
        ↓
User B nhận message realtime ✅
```

## Testing

Để test tương thích, bạn có thể:

1. Giữ nguyên frontend code hiện tại
2. Chỉ thay đổi connection từ Supabase sang WebSocket endpoint
3. Tất cả events sẽ hoạt động như trước

```javascript
// Chỉ cần thay đổi connection method
// const channel = supabase.channel(...)
const ws = new WebSocket(
  `ws://localhost:8000/api/v1/user-chats/ws/${conversationId}?token=${token}`
);

// Tất cả code khác GIỮ NGUYÊN
ws.send(
  JSON.stringify({
    type: 'broadcast',
    event: 'typing',
    payload: { user_id, username, conversation_id, is_typing },
  })
);
```
