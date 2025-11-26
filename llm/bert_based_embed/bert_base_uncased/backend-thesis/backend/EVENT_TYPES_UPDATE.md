# Event Types Update for Book Recommendation System

## Supported Event Types

Hệ thống chỉ xử lý các event types sau đây theo business logic của ứng dụng sách:

### 1. Favorite Actions

- `add_to_favorite`: Thêm sách vào danh sách yêu thích (Score: +10)
- `remove_from_favorite`: Xóa sách khỏi danh sách yêu thích (Score: -5)

### 2. Bookshelf Actions

- `add_to_bookshelf`: Thêm sách vào bookshelf với các status:
  - `read`: Đã đọc (Score: +9)
  - `currently_reading`: Đang đọc (Score: +8)
  - `want_to_read`: Muốn đọc (Score: +5)
- `remove_from_bookshelf`: Xóa sách khỏi bookshelf (Score: -5)

### 3. Interaction Actions

- `dwell`: Thời gian dừng lại xem sách
  - > 300 giây: Score +3
  - > 60 giây: Score +1
  - ≤ 60 giây: Score 0
- `click_on_book`: Click vào sách (Score: +1)

## Files Updated

### 1. enhanced_event_service.py

- `_is_behavior_event()`: Chỉ accept các event types trên
- `_calculate_score_increment()`: Tính điểm theo business logic sách

### 2. realtime_behavior_service.py

- `_handle_event_store_insert()`: Chỉ process các event types được support
- Immediate actions: `add_to_favorite`, `add_to_bookshelf`

### 3. supabase_realtime_service.py

- Cần update tương tự để chỉ process các event types được support

## Event Payload Structure

### add_to_favorite / remove_from_favorite

```json
{
  "book_id": "string",
  "action": "add_to_favorite" | "remove_from_favorite"
}
```

### add_to_bookshelf / remove_from_bookshelf

```json
{
  "book_id": "string",
  "status": "read" | "currently_reading" | "want_to_read",
  "action": "add_to_bookshelf" | "remove_from_bookshelf"
}
```

### dwell

```json
{
  "book_id": "string",
  "dwell_seconds": number,
  "action": "dwell"
}
```

### click_on_book

```json
{
  "book_id": "string",
  "action": "click_on_book"
}
```

## Score Calculation Logic

Điểm tương tác được tính dựa trên:

1. **Base Score**: Điểm cơ bản theo loại action
2. **Time Decay**: Giảm theo thời gian (0.9^(days/30))
3. **Aggregation**: Tổng điểm của tất cả events cho mỗi cặp (user, book)

## Usage Notes

- Events được xử lý realtime qua Supabase
- Scores được update batch theo chu kỳ hoặc immediate cho high-value actions
- Similarity matrix được rebuild khi đủ số lượng users pending
