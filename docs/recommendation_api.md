# Recommendation API Documentation

Tài liệu này mô tả các API endpoints cho hệ thống gợi ý sách hybrid kết hợp giữa Content-based Filtering (CBF) và Collaborative Filtering (CF).

## Base URL

```
/api/v1/recommendations
```

## Endpoints

### 1. Gợi ý sách dựa trên nội dung (Content-based filtering)

Lấy các sách tương tự dựa trên nội dung của một cuốn sách cụ thể.

```
GET /content-based/{isbn13}
```

**Parameters:**

- `isbn13` (path): ISBN-13 của sách cần tìm tương tự
- `limit` (query, optional): Số lượng kết quả gợi ý, mặc định: 10
- `threshold` (query, optional): Ngưỡng điểm tương đồng tối thiểu (0-1), mặc định: 0.3

**Response:**

```json
{
  "success": true,
  "query_book": {
    "isbn13": "9780765326355",
    "title": "The Way of Kings",
    "author": "Brandon Sanderson"
  },
  "similar_books": [
    {
      "isbn13": "9780765330420",
      "title": "Words of Radiance",
      "author": "Brandon Sanderson",
      "categories": ["Fantasy", "Epic"],
      "rating": 4.76,
      "image_url": "https://example.com/image.jpg",
      "description": "...",
      "similarity_score": 0.89,
      "source": "content-based"
    },
    ...
  ]
}
```

### 2. Gợi ý sách dựa trên hành vi người dùng (Collaborative filtering)

Lấy gợi ý sách dựa trên hành vi đọc của các người dùng tương tự.

```
GET /collaborative/{user_id}
```

**Parameters:**

- `user_id` (path): ID của người dùng
- `limit` (query, optional): Số lượng kết quả gợi ý, mặc định: 10

**Response:**

```json
{
  "success": true,
  "similar_books": [
    {
      "isbn13": "9780765326355",
      "title": "The Way of Kings",
      "author": "Brandon Sanderson",
      "categories": ["Fantasy", "Epic"],
      "rating": 4.76,
      "image_url": "https://example.com/image.jpg",
      "description": "...",
      "similarity_score": 0.85,
      "user_count": 15,
      "source": "collaborative"
    },
    ...
  ]
}
```

### 3. Gợi ý sách kết hợp (Hybrid recommendation)

Kết hợp cả hai phương pháp content-based và collaborative với trọng số thích nghi.

```
GET /hybrid/{user_id}
```

**Parameters:**

- `user_id` (path): ID của người dùng
- `isbn13` (query, optional): ISBN-13 của sách dùng cho content-based component
- `limit` (query, optional): Số lượng kết quả gợi ý, mặc định: 10

**Response:**

```json
{
  "success": true,
  "recommendations": [
    {
      "isbn13": "9780765326355",
      "title": "The Way of Kings",
      "author": "Brandon Sanderson",
      "categories": ["Fantasy", "Epic"],
      "rating": 4.76,
      "image_url": "https://example.com/image.jpg",
      "description": "...",
      "similarity_score": 0.92,
      "content_score": 0.89,
      "collaborative_score": 0.85,
      "emotion_score": 0.78,
      "is_content_based": true,
      "is_collaborative": true,
      "source": "hybrid"
    },
    ...
  ],
  "weights": {
    "content": 0.4,
    "collaborative": 0.6
  }
}
```

### 4. Gợi ý sách cá nhân hóa (Personalized recommendation)

Gợi ý sách cá nhân hóa hoàn chỉnh với các trọng số được tinh chỉnh và loại bỏ sách đã đọc.

```
GET /personalized/{user_id}
```

**Parameters:**

- `user_id` (path): ID của người dùng
- `limit` (query, optional): Số lượng kết quả gợi ý, mặc định: 10
- `include_recent` (query, optional): Có sử dụng sách gần đây nhất để đề xuất hay không, mặc định: true

**Response:**

```json
{
  "success": true,
  "user_id": "user123",
  "recommendations": [
    {
      "isbn13": "9780765326355",
      "title": "The Way of Kings",
      "author": "Brandon Sanderson",
      "categories": ["Fantasy", "Epic"],
      "rating": 4.76,
      "image_url": "https://example.com/image.jpg",
      "description": "...",
      "similarity_score": 0.92,
      "source": "hybrid"
    },
    ...
  ],
  "has_recent_activity": true
}
```

### 5. Gợi ý sách phổ biến (Popular recommendation)

Lấy các sách phổ biến và được đánh giá cao.

```
GET /popular
```

**Parameters:**

- `num_results` (query, optional): Số lượng kết quả gợi ý, mặc định: 10

### 6. Gợi ý sách theo từ khóa tìm kiếm

Lấy các sách liên quan đến từ khóa tìm kiếm.

```
POST /
```

**Request body:**

```json
{
  "query": "dragon fantasy adventure",
  "num_results": 10,
  "similarity_threshold": 0.5
}
```

## Nguyên lý hoạt động

Hệ thống sử dụng phương pháp hybrid recommendation kết hợp:

1. **Content-based Filtering**: Sử dụng BERT embeddings để phân tích ngữ nghĩa và tìm kiếm sách tương tự.
2. **Collaborative Filtering**: Phân tích hành vi người dùng và tìm người dùng tương tự.
3. **Emotion Analysis**: Sử dụng profile cảm xúc của người dùng để điều chỉnh gợi ý.
4. **Time Decay**: Ưu tiên sách mới hơn trong kết quả.

Trọng số được điều chỉnh tự động dựa trên lượng dữ liệu của người dùng:

- Người dùng mới (<5 tương tác): CBF 80%, CF 20%
- Người dùng trung bình (5-20 tương tác): CBF 60%, CF 40%
- Người dùng tích cực (>20 tương tác): CBF 40%, CF 60%
