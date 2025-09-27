# Google Custom Search Integration

## 📖 Tổng quan

Hệ thống đã được tích hợp Google Custom Search API làm fallback khi tìm kiếm semantic trong database local không đạt độ tương đồng yêu cầu (< 0.6) hoặc có ít kết quả (< 2 cuốn sách).

## 🔧 Cấu hình

### 1. Google Custom Search API Setup

1. **Tạo Google Cloud Project**:

   - Truy cập [Google Cloud Console](https://console.cloud.google.com/)
   - Tạo project mới hoặc chọn project hiện có
   - Enable Custom Search JSON API

2. **Tạo API Key**:

   - Vào "APIs & Services" > "Credentials"
   - Click "Create Credentials" > "API key"
   - Sao chép API key

3. **Tạo Custom Search Engine**:
   - Truy cập [Programmable Search Engine](https://programmablesearchengine.google.com/)
   - Click "Add"
   - Cấu hình search engine:
     - Sites to search: `*.goodreads.com`, `*.amazon.com`, `*.google.com/books`
     - Name: "Book Search Engine"
   - Lấy Search Engine ID

### 2. Environment Variables

Tạo file `.env` trong thư mục backend:

```env
# Google Custom Search API Configuration
API_KEY=your_google_api_key_here
SEARCH_ENGINE_ID=your_google_cse_id_here

# Database Configuration
DB_PASS=your_supabase_password

# LLM API Keys
HUGGINGFACEHUB_API_TOKEN=your_hf_token
MISTRAL_API_KEY=your_mistral_key
LITELLM_API_KEY=your_litellm_key

# JWT Configuration
JWT_SECRET=your-super-secret-jwt-key-change-this-in-production
```

## 🚀 Cách hoạt động

### Luồng Tìm kiếm Hybrid

1. **Tìm kiếm Local (Semantic Search)**:

   ```
   User Query → BERT Embeddings → Vector Similarity → Local Books
   ```

2. **Đánh giá kết quả Local**:

   - Kiểm tra `max_similarity_score`
   - Đếm số lượng kết quả

3. **Fallback Logic**:

   ```python
   if max_similarity < 0.6 or len(local_books) < 2:
       # Trigger Google Search fallback
       google_results = await _google_search_books(enhanced_query)
       combined_results = local_books + google_books[:3]
   ```

4. **Kết hợp kết quả**:
   - Merge local + Google results
   - Score Google results với query gốc
   - Trả về combined response

### Query Enhancement cho Google Search

```python
def _enhance_search_query_for_google(query):
    # Làm sạch query
    # Thêm keywords liên quan sách
    # Tối ưu cho Google search
    return enhanced_query
```

## 📊 Response Structure

### Khi có Google Fallback

```json
{
  "books": [
    {
      "id": "local_book_1",
      "title": "...",
      "similarity_score": 0.45,
      "source": "semantic_local"
    },
    {
      "title": "Google Book 1",
      "authors": ["..."],
      "similarity_score": 0.75,
      "source": "google_search",
      "external_url": "https://..."
    }
  ],
  "local_count": 1,
  "external_count": 2,
  "fallback_used": true,
  "sources": ["semantic_local", "google_search"]
}
```

## 🔍 Debugging

### Logs quan trọng

```
🔍 Low similarity (0.45), trying Google Search fallback
✅ Google Search found 3 additional books
⚠️ Google API credentials not configured, skipping fallback
❌ Google Search fallback error: <error_details>
```

### Kiểm tra cấu hình

```python
# Test Google API connection
from app.core.config import settings
print(f"API Key: {settings.GOOGLE_API_KEY[:10]}...")
print(f"CSE ID: {settings.GOOGLE_CSE_ID}")
```

## 📈 Performance Optimization

### Rate Limiting

- Google Custom Search: 100 queries/day (free tier)
- Implement caching cho Google results
- Batch multiple queries nếu cần

### Scoring Algorithm

```python
def _score_google_result(book, original_query):
    # Title similarity weight: 0.4
    # Author similarity weight: 0.3
    # Description similarity weight: 0.3
    return combined_score
```

## 🛠️ Monitoring

### Metrics cần theo dõi

- `fallback_trigger_rate`: Tỷ lệ trigger Google fallback
- `google_api_success_rate`: Tỷ lệ thành công Google API calls
- `avg_response_time`: Thời gian response trung bình
- `combined_results_quality`: Chất lượng kết quả kết hợp

### Alert thresholds

- Fallback rate > 30%: Cần cải thiện local search quality
- Google API error rate > 5%: Kiểm tra credentials/quota
- Response time > 3s: Cần optimize

## 🔧 Troubleshooting

### Common Issues

1. **"Google API credentials not configured"**

   - Kiểm tra `.env` file
   - Verify API key và CSE ID

2. **"Google Search fallback failed"**

   - Check API quota đã hết chưa
   - Verify CSE configuration

3. **Slow response times**

   - Add caching layer
   - Reduce Google results limit
   - Optimize query enhancement

4. **Low quality Google results**
   - Improve CSE site configuration
   - Enhance scoring algorithm
   - Filter duplicate results

## 🚧 Future Enhancements

1. **Multi-source Fallback**:

   - OpenLibrary API
   - BooksCrossing dataset
   - Goodreads scraping

2. **Intelligent Fallback**:

   - ML model để predict khi nào cần fallback
   - User preference learning

3. **Result Quality**:
   - Advanced scoring với ML
   - User feedback integration
   - A/B testing cho scoring algorithms

## 🎯 Usage Examples

```python
# Chat với low similarity - trigger fallback
user_input = "Tôi muốn tìm sách về AI ethics"
# → Local search: similarity = 0.35
# → Google fallback triggered
# → Combined results returned

# Chat với high similarity - no fallback
user_input = "sách Sapiens Yuval Noah Harari"
# → Local search: similarity = 0.89
# → No fallback needed
```
