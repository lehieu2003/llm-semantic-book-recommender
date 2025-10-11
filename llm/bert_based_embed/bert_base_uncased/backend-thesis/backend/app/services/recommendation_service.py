import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import math
from collections import defaultdict
import numpy as np

from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.schemas.book import Book
from app.core.database import get_db_connection
from app.services.embedding_service import get_embedding_service
from app.services.advanced_search_service import get_advanced_search_service
from app.services.external_book_service import get_external_book_service

logger = logging.getLogger(__name__)


class RecommendationService:
    """
    Service for book recommendations using BERT embeddings and Supabase database.
    """
    
    def __init__(self):
        """Initialize the recommendation service."""
        self.embedding_service = None
        self.search_service = None
    
    async def _init_services(self):
        """Initialize embedding and search services."""
        if not self.embedding_service:
            self.embedding_service = get_embedding_service()
            await self.embedding_service.init_model()
        
        if not self.search_service:
            self.search_service = get_advanced_search_service()
    
    async def get_recommendations(self, request: RecommendationRequest) -> RecommendationResponse:
        """
        Get book recommendations based on a query using semantic search from database.
        
        Args:
            request: The recommendation request
            
        Returns:
            Recommendation response with recommended books and similarity scores
        """
        try:
            # Initialize services if needed
            await self._init_services()
            
            # Use semantic search to find similar books from database
            search_results = await self.search_service.semantic_search(
                query=request.query,
                limit=request.num_results,
                threshold=0.3  # Lower threshold for recommendations
            )
            
            # Convert search results to books and similarity scores
            recommended_books = []
            similarity_scores = []
            
            for result in search_results.get("books", []):
                similarity_scores.append(result.get("similarity_score", 0.0))
                
                # Create Book object from database result
                book = Book(
                    id=result.get("id"),
                    title=result.get("title", "Unknown"),
                    author=result.get("author", "Unknown"),
                    description=result.get("description"),
                    categories=result.get("categories", []),
                    rating=result.get("rating"),
                    image_url=result.get("image_url"),
                    isbn=result.get("isbn"),
                    publication_date=result.get("publication_date"),
                    page_count=result.get("page_count"),
                    language=result.get("language", "en"),
                    publisher=result.get("publisher"),
                    price=result.get("price"),
                    availability=result.get("availability", True)
                )
                recommended_books.append(book)
            
            # If no semantic results, try hybrid search
            if not recommended_books:
                logger.info(f"No semantic results for query: {request.query}, trying hybrid search")
                
                hybrid_results = await self.search_service.hybrid_combined_search(
                    query=request.query,
                    semantic_weight=0.6,
                    keyword_weight=0.4,
                    limit=request.num_results
                )
                
                for result in hybrid_results.get("books", []):
                    similarity_scores.append(result.get("combined_score", 0.0))
                    
                    book = Book(
                        id=result.get("id"),
                        title=result.get("title", "Unknown"),
                        author=result.get("author", "Unknown"),
                        description=result.get("description"),
                        categories=result.get("categories", []),
                        rating=result.get("rating"),
                        image_url=result.get("image_url"),
                        isbn=result.get("isbn"),
                        publication_date=result.get("publication_date"),
                        page_count=result.get("page_count"),
                        language=result.get("language", "en"),
                        publisher=result.get("publisher"),
                        price=result.get("price"),
                        availability=result.get("availability", True)
                    )
                    recommended_books.append(book)
            
            # If still no results, get popular books from database
            if not recommended_books:
                logger.info("No search results, fetching popular books from database")
                popular_books = await self._get_popular_books(request.num_results)
                recommended_books = popular_books
                similarity_scores = [0.5] * len(popular_books)  # Default similarity
            
            return RecommendationResponse(
                books=recommended_books,
                query=request.query,
                similarity_scores=similarity_scores
            )
            
        except Exception as e:
            logger.error(f"Error in recommendation service: {str(e)}")
            
            # Fallback: get popular books from database
            try:
                popular_books = await self._get_popular_books(request.num_results)
                return RecommendationResponse(
                    books=popular_books,
                    query=request.query,
                    similarity_scores=[0.5] * len(popular_books)
                )
            except Exception as fallback_error:
                logger.error(f"Fallback error: {str(fallback_error)}")
                
                # Last resort: return empty response
                return RecommendationResponse(
                    books=[],
                    query=request.query,
                    similarity_scores=[]
                )
    
    async def _get_popular_books(self, limit: int = 10) -> List[Book]:
        """
        Get popular books from database based on rating.
        
        Args:
            limit: Number of books to return
            
        Returns:
            List of popular books
        """
        try:
            async with get_db_connection() as conn:
                query = """
                    SELECT id, title, author, description, categories, rating, 
                           image_url, isbn, publication_date, page_count, 
                           language, publisher, price, availability
                    FROM books 
                    WHERE rating IS NOT NULL 
                    ORDER BY rating DESC, id ASC
                    LIMIT $1
                """
                
                rows = await conn.fetch(query, limit)
                
                books = []
                for row in rows:
                    book = Book(
                        id=row["id"],
                        title=row["title"],
                        author=row["author"],
                        description=row["description"],
                        categories=row["categories"] or [],
                        rating=row["rating"],
                        image_url=row["image_url"],
                        isbn=row["isbn"],
                        publication_date=row["publication_date"],
                        page_count=row["page_count"],
                        language=row["language"] or "en",
                        publisher=row["publisher"],
                        price=row["price"],
                        availability=row.get("availability", True)
                    )
                    books.append(book)
                
                return books
                
        except Exception as e:
            logger.error(f"Error fetching popular books: {str(e)}")
            return []
    
    async def get_user_based_recommendations(
        self, 
        user_id: str, 
        num_results: int = 10
    ) -> RecommendationResponse:
        """
        Get personalized recommendations based on user's reading history and favorites.
        
        Args:
            user_id: ID of the user
            num_results: Number of recommendations to return
            
        Returns:
            Personalized recommendation response
        """
        try:
            await self._init_services()
            
            # Get user's favorite books and reading history
            user_interests = await self._get_user_interests(user_id)
            
            if not user_interests:
                # No user history, return popular books
                popular_books = await self._get_popular_books(num_results)
                return RecommendationResponse(
                    books=popular_books,
                    query=f"popular_books_for_user_{user_id}",
                    similarity_scores=[0.5] * len(popular_books)
                )
            
            # Create query from user interests
            interests_query = " ".join(user_interests)
            
            # Get recommendations based on user interests
            request = RecommendationRequest(
                query=interests_query,
                num_results=num_results
            )
            
            return await self.get_recommendations(request)
            
        except Exception as e:
            logger.error(f"Error in user-based recommendations: {str(e)}")
            
            # Fallback to popular books
            popular_books = await self._get_popular_books(num_results)
            return RecommendationResponse(
                books=popular_books,
                query=f"fallback_for_user_{user_id}",
                similarity_scores=[0.5] * len(popular_books)
            )
    
    async def _get_user_interests(self, user_id: str) -> List[str]:
        """
        Extract user interests from favorites and reading history.
        
        Args:
            user_id: ID of the user
            
        Returns:
            List of interest keywords/categories
        """
        try:
            async with get_db_connection() as conn:
                # Get user's favorite books categories and titles
                query = """
                    SELECT DISTINCT b.categories, b.title, b.author, b.description
                    FROM favorites f
                    JOIN books b ON f.book_id = b.id
                    WHERE f.user_id = $1
                    LIMIT 20
                """
                
                rows = await conn.fetch(query, user_id)
                
                interests = []
                for row in rows:
                    # Add categories
                    if row["categories"]:
                        interests.extend(row["categories"])
                    
                    # Add key words from title and author
                    if row["title"]:
                        interests.extend(row["title"].split()[:3])  # First 3 words
                    if row["author"]:
                        interests.extend(row["author"].split()[:2])  # First 2 words
                
                # Remove duplicates and limit
                unique_interests = list(set(interests))[:10]
                return unique_interests
                
        except Exception as e:
            logger.error(f"Error getting user interests: {str(e)}")
            return []

    def get_db_conn(self):
        """Get database connection."""
        return get_db_connection()
        
    async def get_sync_db_conn(self):
        """Get synchronous database connection for compatibility with existing code."""
        # Create a regular synchronous connection for methods that use cursor()
        try:
            import os
            import psycopg
            from psycopg.rows import dict_row
            
            host = os.getenv('DB_HOST')
            database = os.getenv('DB_NAME')
            user = os.getenv('DB_USER')
            password = os.getenv('DB_PASS')
            port = os.getenv('DB_PORT', 5432)
            
            conn = psycopg.connect(
                host=host,
                dbname=database,
                user=user,
                password=password,
                port=port,
                row_factory=dict_row
            )
            return conn
        except Exception as e:
            logger.error(f"Error creating synchronous database connection: {e}")
            return None
    
    async def get_content_based_recommendations(self, isbn13: str, limit: int = 10, threshold: float = 0.3) -> Dict:
        """
        Lấy sách tương tự dựa trên nội dung (embeddings) của một cuốn sách.
        
        Args:
            isbn13: ISBN-13 của cuốn sách cần tìm tương tự
            limit: Số lượng kết quả tối đa
            threshold: Ngưỡng điểm tương đồng tối thiểu (0-1)
            
        Returns:
            Dict chứa kết quả tìm kiếm sách tương tự
        """
        try:
            # Initialize services if needed
            await self._init_services()
            
            # Get book details by ISBN
            conn = await self.get_sync_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                with conn.cursor() as cur:
                    # Get book details and embedding
                    cur.execute("""
                        SELECT b.title, b.author, e.embedding
                        FROM books b
                        JOIN book_embeddings_bert_base e ON b.isbn13 = e.isbn13
                        WHERE b.isbn13 = %s
                    """, (isbn13,))
                    
                    book_data = cur.fetchone()
                    if not book_data:
                        return {"success": False, "error": "Book not found"}
                    
                    title, author, embedding = book_data
                    
                    # Use the embedding to find similar books
                    cur.execute("""
                        SELECT 
                            b.isbn13,
                            b.title,
                            b.author,
                            b.categories,
                            b.rating,
                            b.image_url,
                            b.description,
                            1 - (e.embedding <=> %s) AS similarity_score
                        FROM 
                            books b
                        JOIN 
                            book_embeddings_bert_base e ON b.isbn13 = e.isbn13
                        WHERE 
                            b.isbn13 != %s AND
                            1 - (e.embedding <=> %s) > %s
                        ORDER BY 
                            similarity_score DESC
                        LIMIT %s
                    """, (embedding, isbn13, embedding, threshold, limit))
                    
                    similar_books = []
                    for row in cur.fetchall():
                        similar_books.append({
                            "isbn13": row[0],
                            "title": row[1],
                            "author": row[2],
                            "categories": row[3],
                            "rating": row[4],
                            "image_url": row[5],
                            "description": row[6],
                            "similarity_score": row[7],
                            "source": "content-based"
                        })
                    
                    return {
                        "success": True,
                        "query_book": {"isbn13": isbn13, "title": title, "author": author},
                        "similar_books": similar_books
                    }
            finally:
                if conn:
                    conn.close()
                
        except Exception as e:
            logger.error(f"Error in content-based recommendation: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def get_collaborative_recommendations(self, user_id: str, limit: int = 10) -> Dict:
        """
        Lấy sách tương tự dựa trên hành vi của người dùng khác (collaborative filtering).
        
        Args:
            user_id: ID của người dùng
            limit: Số lượng kết quả tối đa
            
        Returns:
            Dict chứa kết quả gợi ý sách từ CF
        """
        try:
            conn = await self.get_sync_db_conn()
            if not conn:
                return {"success": False, "error": "Could not establish database connection"}
            
            try:
                with conn.cursor() as cur:
                    # 1. Lấy danh sách sách mà user hiện tại đã tương tác
                    cur.execute("""
                        SELECT isbn13, MAX(explicit_rating) as rating
                        FROM user_item_interactions
                        WHERE user_id = %s
                        GROUP BY isbn13
                    """, (user_id,))
                    
                    user_books = {}
                    for row in cur.fetchall():
                        user_books[row[0]] = row[1]
                    
                    if not user_books:
                        return {"success": False, "error": "No interaction history for this user"}
                    
                    # 2. Tìm người dùng tương tự (User-based CF)
                    similar_users_query = """
                        WITH user_similarities AS (
                            SELECT
                                ui2.user_id,
                                COUNT(ui2.isbn13) AS common_books,
                                SUM(CASE 
                                    WHEN ui1.explicit_rating > 0 AND ui2.explicit_rating > 0 
                                    THEN ABS(ui1.explicit_rating - ui2.explicit_rating) 
                                    ELSE 0 
                                END) AS rating_difference
                            FROM
                                user_item_interactions ui1
                            JOIN 
                                user_item_interactions ui2 ON ui1.isbn13 = ui2.isbn13
                            WHERE
                                ui1.user_id = %s AND
                                ui2.user_id != %s
                            GROUP BY
                                ui2.user_id
                            HAVING
                                COUNT(ui2.isbn13) >= 2
                            ORDER BY
                                common_books DESC,
                                rating_difference ASC
                            LIMIT 20
                        )
                        SELECT * FROM user_similarities
                    """
                    
                    cur.execute(similar_users_query, (user_id, user_id))
                    similar_users = cur.fetchall()
                    
                    if not similar_users:
                        return {"success": False, "error": "No similar users found"}
                    
                    # 3. Lấy sách từ người dùng tương tự mà user hiện tại chưa đọc
                    similar_user_ids = [user[0] for user in similar_users]
                    placeholders = ', '.join(['%s'] * len(similar_user_ids))
                    
                    recommendations_query = f"""
                        WITH user_similarity AS (
                            SELECT
                                ui.user_id,
                                ui.isbn13,
                                MAX(ui.explicit_rating) as user_rating,
                                COUNT(*) OVER(PARTITION BY ui.user_id) as total_ratings
                            FROM
                                user_item_interactions ui
                            WHERE
                                ui.user_id IN ({placeholders}) AND
                                ui.isbn13 NOT IN (
                                    SELECT isbn13 FROM user_item_interactions WHERE user_id = %s
                                )
                            GROUP BY ui.user_id, ui.isbn13
                        ),
                        weighted_ratings AS (
                            SELECT
                                us.isbn13,
                                SUM(us.user_rating * (us.total_ratings / 
                                    (SELECT SUM(total_ratings) FROM user_similarity))) as weighted_score,
                                COUNT(*) as user_count
                            FROM user_similarity us
                            GROUP BY us.isbn13
                            HAVING COUNT(*) >= 1
                        )
                        SELECT
                            b.isbn13,
                            b.title,
                            b.author,
                            b.categories,
                            b.rating,
                            b.image_url,
                            b.description,
                            wr.weighted_score as similarity_score,
                            wr.user_count
                        FROM
                            weighted_ratings wr
                        JOIN
                            books b ON wr.isbn13 = b.isbn13
                        ORDER BY
                            wr.weighted_score DESC,
                            wr.user_count DESC,
                            b.rating DESC
                        LIMIT %s
                    """
                    
                    query_params = similar_user_ids + [user_id, limit]
                    cur.execute(recommendations_query, query_params)
                    
                    collaborative_books = []
                    for row in cur.fetchall():
                        collaborative_books.append({
                            "isbn13": row[0],
                            "title": row[1],
                            "author": row[2],
                            "categories": row[3],
                            "rating": row[4],
                            "image_url": row[5],
                            "description": row[6],
                            "similarity_score": row[7],
                            "user_count": row[8],
                            "source": "collaborative"
                        })
                    
                    return {
                        "success": True,
                        "similar_books": collaborative_books
                    }
            finally:
                if conn:
                    conn.close()
                
        except Exception as e:
            logger.error(f"Error in collaborative recommendation: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def _get_user_emotion_profile(self, user_id: str) -> Dict:
        """
        Tính toán emotion profile của user dựa trên lịch sử đọc/favorite.
        
        Args:
            user_id: ID của người dùng
            
        Returns:
            Dict chứa emotion profile của người dùng
        """
        try:
            conn = self.get_sync_db_conn()
            if not conn:
                return None
            
            try:
                with conn.cursor() as cur:
                    # Query sách user đã thích/đánh giá cao
                    cur.execute("""
                        SELECT 
                            b.anger, b.fear, b.joy, b.sadness, b.surprise, b.neutral,
                            COALESCE(ui.explicit_rating, 3.0) as user_rating
                        FROM 
                            user_item_interactions ui
                        JOIN 
                            books b ON ui.isbn13 = b.isbn13
                        WHERE 
                            ui.user_id = %s AND
                            (ui.explicit_rating >= 3.0 OR ui.status = 'favorite')
                    """, (user_id,))
                    
                    books = cur.fetchall()
                    if not books:
                        return None
                    
                    # Tính trung bình các trường emotion (có trọng số)
                    total_weight = 0
                    emotion_sums = {
                        "anger": 0, "fear": 0, "joy": 0,
                        "sadness": 0, "surprise": 0, "neutral": 0
                    }
                    
                    for book in books:
                        weight = book[6]  # user_rating as weight
                        total_weight += weight
                        
                        for i, emotion in enumerate(emotion_sums.keys()):
                            emotion_value = book[i] or 0  # Handle None values
                            emotion_sums[emotion] += emotion_value * weight
                    
                    if total_weight > 0:
                        emotion_profile = {
                            emotion: emotion_sum / total_weight
                            for emotion, emotion_sum in emotion_sums.items()
                        }
                        return emotion_profile
                    else:
                        return None
            finally:
                conn.close()
                
        except Exception as e:
            logger.error(f"Error getting emotion profile: {e}", exc_info=True)
            return None
    
    def _rerank_by_emotion(self, books: List[Dict], user_profile: Dict) -> List[Dict]:
        """
        Rerank book recommendations based on emotion matching with user profile.
        
        Args:
            books: List of book recommendations
            user_profile: User emotion profile
            
        Returns:
            Reranked list of books
        """
        if not user_profile or not books:
            return books
        
        # Calculate emotion similarity score for each book
        for book in books:
            # Extract book emotions (ensure they exist or default to 0)
            book_emotions = {
                "anger": book.get("anger", 0) or 0,
                "fear": book.get("fear", 0) or 0,
                "joy": book.get("joy", 0) or 0,
                "sadness": book.get("sadness", 0) or 0,
                "surprise": book.get("surprise", 0) or 0,
                "neutral": book.get("neutral", 0) or 0
            }
            
            # Cosine similarity between user profile and book emotions
            dot_product = sum(user_profile[emotion] * book_emotions[emotion] for emotion in user_profile)
            user_magnitude = math.sqrt(sum(value**2 for value in user_profile.values()))
            book_magnitude = math.sqrt(sum(value**2 for value in book_emotions.values()))
            
            if user_magnitude == 0 or book_magnitude == 0:
                emotion_score = 0
            else:
                emotion_score = dot_product / (user_magnitude * book_magnitude)
            
            # Update similarity score with emotion component (weight: 0.3)
            original_score = book.get("similarity_score", 0)
            book["similarity_score"] = (original_score * 0.7) + (emotion_score * 0.3)
            book["emotion_score"] = emotion_score
        
        # Rerank books by updated similarity score
        books.sort(key=lambda x: x["similarity_score"], reverse=True)
        return books
    
    def _apply_time_decay(self, recommendations: List[Dict], days_cutoff: int = 730) -> List[Dict]:
        """
        Áp dụng time decay factor - ưu tiên sách mới hơn.
        
        Args:
            recommendations: Danh sách gợi ý sách
            days_cutoff: Số ngày tối đa xem là "mới" (default 2 năm)
            
        Returns:
            Danh sách gợi ý đã áp dụng time decay
        """
        current_date = datetime.now()
        
        for book in recommendations:
            # Lấy ngày xuất bản (nếu có)
            pub_date = book.get("publication_date")
            
            if pub_date and isinstance(pub_date, datetime):
                # Tính số ngày từ lúc xuất bản
                days_since_published = (current_date - pub_date).days
                
                # Áp dụng hàm decay
                decay_factor = math.exp(-0.0005 * min(days_since_published, days_cutoff))
                
                # Áp dụng decay cho điểm gợi ý (trọng số 0.2)
                original_score = book["similarity_score"]
                book["similarity_score"] = (original_score * 0.8) + (decay_factor * 0.2)
                book["recency_factor"] = decay_factor
        
        # Rerank books
        recommendations.sort(key=lambda x: x["similarity_score"], reverse=True)
        return recommendations
    
    def _combine_recommendations(self, content_recs: List[Dict], collab_recs: List[Dict],
                                alpha: float = 0.5, beta: float = 0.5) -> List[Dict]:
        """
        Kết hợp content-based và collaborative recommendations.
        
        Args:
            content_recs: Danh sách gợi ý từ content-based filtering
            collab_recs: Danh sách gợi ý từ collaborative filtering
            alpha: Trọng số cho content-based (0-1)
            beta: Trọng số cho collaborative (0-1)
            
        Returns:
            Danh sách gợi ý kết hợp
        """
        # Normalize alpha và beta
        total = alpha + beta
        alpha = alpha / total
        beta = beta / total
        
        # Tạo dictionary lưu kết quả kết hợp
        combined_books = {}
        
        # Thêm sách từ content-based recommendations
        for book in content_recs:
            isbn13 = book["isbn13"]
            score = book.get("similarity_score", 0) * alpha
            combined_books[isbn13] = {
                **book,
                "similarity_score": score,
                "content_score": book.get("similarity_score", 0),
                "collaborative_score": 0,
                "is_content_based": True,
                "is_collaborative": False
            }
        
        # Thêm hoặc cập nhật với sách từ collaborative recommendations
        for book in collab_recs:
            isbn13 = book["isbn13"]
            collab_score = book.get("similarity_score", 0) * beta
            
            if isbn13 in combined_books:
                # Đã có từ content-based, cộng thêm điểm
                combined_books[isbn13]["similarity_score"] += collab_score
                combined_books[isbn13]["collaborative_score"] = book.get("similarity_score", 0)
                combined_books[isbn13]["is_collaborative"] = True
            else:
                # Chưa có, thêm mới
                combined_books[isbn13] = {
                    **book,
                    "similarity_score": collab_score,
                    "content_score": 0,
                    "collaborative_score": book.get("similarity_score", 0),
                    "is_content_based": False,
                    "is_collaborative": True
                }
        
        # Chuyển kết quả về dạng list và sắp xếp theo similarity_score
        result = list(combined_books.values())
        result.sort(key=lambda x: x["similarity_score"], reverse=True)
        
        return result
    
    async def get_hybrid_recommendations(self, user_id: str, isbn13: str = None, limit: int = 10) -> Dict:
        """
        Kết hợp content-based và collaborative recommendations.
        
        Args:
            user_id: ID của người dùng
            isbn13: ISBN13 của sách (nếu có) để dùng content-based
            limit: Số lượng kết quả tối đa
            
        Returns:
            Dict chứa kết quả gợi ý hybrid
        """
        try:
            # Lấy adaptive weights
            weights = await self._get_adaptive_weights(user_id)
            alpha = weights["content"]  # content-based weight
            beta = weights["collaborative"]  # collaborative weight
            
            # Lấy recommendations từ cả 2 nguồn
            content_results = {"success": False, "similar_books": []}
            if isbn13:
                content_results = await self.get_content_based_recommendations(isbn13, limit=limit*2)
            
            collab_results = await self.get_collaborative_recommendations(user_id, limit=limit*2)
            
            content_recs = content_results.get("similar_books", []) if content_results.get("success", False) else []
            collab_recs = collab_results.get("similar_books", []) if collab_results.get("success", False) else []
            
            # Kiểm tra xem có đủ dữ liệu không
            if not content_recs and not collab_recs:
                return {
                    "success": False,
                    "error": "Insufficient data for recommendations"
                }
            
            # Kết hợp và normalize scores
            hybrid_recs = self._combine_recommendations(
                content_recs, collab_recs, alpha=alpha, beta=beta
            )
            
            # Emotion-based reranking (nếu có data)
            user_emotion_profile = await self._get_user_emotion_profile(user_id)
            if user_emotion_profile and hybrid_recs:
                hybrid_recs = self._rerank_by_emotion(hybrid_recs, user_emotion_profile)
            
            # Áp dụng time decay factor
            hybrid_recs = self._apply_time_decay(hybrid_recs)
            
            return {
                "success": True,
                "recommendations": hybrid_recs[:limit],
                "weights": {"content": alpha, "collaborative": beta}
            }
            
        except Exception as e:
            logger.error(f"Error in hybrid recommendation: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
    
    async def _get_adaptive_weights(self, user_id: str) -> Dict[str, float]:
        """
        Điều chỉnh trọng số dựa trên số lượng dữ liệu của người dùng.
        
        Args:
            user_id: ID của người dùng
            
        Returns:
            Dict chứa trọng số cho content-based và collaborative
        """
        try:
            conn = self.get_sync_db_conn()
            if not conn:
                return {"content": 0.7, "collaborative": 0.3}  # Default weights
            
            try:
                with conn.cursor() as cur:
                    # Đếm số lượng tương tác của user
                    cur.execute("""
                        SELECT COUNT(*) FROM user_item_interactions
                        WHERE user_id = %s
                    """, (user_id,))
                    
                    count = cur.fetchone()[0] or 0
                    
                    # Điều chỉnh trọng số dựa trên số lượng tương tác
                    if count < 5:
                        # Người dùng mới, ưu tiên content-based
                        return {"content": 0.8, "collaborative": 0.2}
                    elif count < 20:
                        # Người dùng có một số tương tác
                        return {"content": 0.6, "collaborative": 0.4}
                    else:
                        # Người dùng có nhiều tương tác
                        return {"content": 0.4, "collaborative": 0.6}
            finally:
                conn.close()
                
        except Exception as e:
            logger.error(f"Error getting adaptive weights: {e}", exc_info=True)
            # Default fallback weights
            return {"content": 0.7, "collaborative": 0.3}

    async def get_personalized_recommendations(self, user_id: str, limit: int = 10, 
                                              include_recent: bool = True) -> Dict:
        """
        Get personalized recommendations for a user based on their reading history and favorites.
        
        Args:
            user_id: User ID
            limit: Maximum number of results
            include_recent: Whether to include recently read books in the calculation
            
        Returns:
            Dict with personalized recommendations
        """
        try:
            conn = self.get_sync_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            try:
                # 1. Get user's recent books
                recent_isbn = None
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT isbn13
                        FROM user_item_interactions
                        WHERE user_id = %s
                        ORDER BY last_interaction DESC
                        LIMIT 1
                    """, (user_id,))
                    
                    result = cur.fetchone()
                    if result:
                        recent_isbn = result[0]
                
                # 2. Get hybrid recommendations
                hybrid_results = await self.get_hybrid_recommendations(
                    user_id=user_id, 
                    isbn13=recent_isbn if include_recent else None,
                    limit=limit
                )
                
                # 3. Get user's bookshelf and favorites to exclude
                user_books = set()
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT DISTINCT isbn13
                        FROM user_item_interactions
                        WHERE user_id = %s
                    """, (user_id,))
                    
                    for row in cur.fetchall():
                        user_books.add(row[0])
                
                # 4. Filter recommendations
                filtered_recs = []
                for book in hybrid_results.get("recommendations", []):
                    isbn13 = book.get("isbn13")
                    if isbn13 and isbn13 not in user_books:
                        filtered_recs.append(book)
                
                # 5. Fill with popular books if needed
                if len(filtered_recs) < limit:
                    remaining = limit - len(filtered_recs)
                    
                    existing_isbns = {book.get("isbn13") for book in filtered_recs}
                    
                    with conn.cursor() as cur:
                        placeholders = ', '.join(['%s'] * len(user_books)) if user_books else 'NULL'
                        query = f"""
                            SELECT 
                                isbn13, 
                                title, 
                                author, 
                                categories, 
                                rating, 
                                image_url, 
                                description
                            FROM books
                            WHERE isbn13 NOT IN ({placeholders})
                            ORDER BY rating DESC, publication_date DESC
                            LIMIT %s
                        """
                        
                        params = list(user_books) + [remaining]
                        if not user_books:
                            params = [remaining]
                            query = """
                                SELECT 
                                    isbn13, 
                                    title, 
                                    author, 
                                    categories, 
                                    rating, 
                                    image_url, 
                                    description
                                FROM books
                                ORDER BY rating DESC, publication_date DESC
                                LIMIT %s
                            """
                        
                        cur.execute(query, params)
                        
                        for row in cur.fetchall():
                            isbn13 = row[0]
                            if isbn13 not in existing_isbns:
                                filtered_recs.append({
                                    "isbn13": isbn13,
                                    "title": row[1],
                                    "author": row[2],
                                    "categories": row[3],
                                    "rating": row[4],
                                    "image_url": row[5],
                                    "description": row[6],
                                    "similarity_score": 0.5,  # Default score for popular books
                                    "source": "popular"
                                })
                
                return {
                    "success": True,
                    "user_id": user_id,
                    "recommendations": filtered_recs[:limit],
                    "has_recent_activity": recent_isbn is not None
                }
            finally:
                conn.close()
        except Exception as e:
            logger.error(f"Error getting personalized recommendations: {e}", exc_info=True)
            return {"success": False, "error": str(e)}
            
    async def get_recommendations_with_external_fallback(
        self, 
        query: str, 
        limit: int = 10, 
        similarity_threshold: float = 0.6,
        save_external: bool = True
    ) -> Dict[str, Any]:
        """
        Tìm kiếm sách dựa trên query, với fallback sang external APIs khi không tìm thấy kết quả có độ tương đồng cao.
        
        Args:
            query: Query tìm kiếm
            limit: Số lượng kết quả tối đa
            similarity_threshold: Ngưỡng độ tương đồng để quyết định có sử dụng external APIs hay không
            save_external: Có lưu sách từ external APIs vào database hay không
            
        Returns:
            Dict chứa kết quả tìm kiếm
        """
        try:
            # Initialize services if needed
            await self._init_services()
            
            # First, try local database
            search_results = await self.search_service.semantic_search(
                query=query,
                limit=limit,
                threshold=0.3  # Lower threshold to get some results
            )
            
            # Process local results
            local_books = []
            for book in search_results.get("books", []):
                local_books.append(book)
            
            # Check if we have good enough local results
            if local_books and local_books[0].get("similarity_score", 0) >= similarity_threshold:
                return {
                    "success": True,
                    "source": "local",
                    "books": local_books,
                    "top_similarity": local_books[0].get("similarity_score", 0)
                }
            
            # If no good local results, try external APIs
            external_service = get_external_book_service()
            external_results = await external_service.search_external(query, limit)
            
            if not external_results.get("success", False):
                # If external search failed, return whatever local results we have
                return {
                    "success": len(local_books) > 0,
                    "source": "local_fallback",
                    "books": local_books,
                    "top_similarity": local_books[0].get("similarity_score", 0) if local_books else 0,
                    "external_error": external_results.get("error")
                }
            
            # If save_external is True, save the external books to database
            if save_external:
                for book in external_results.get("books", [])[:3]:  # Only save top 3
                    await external_service.save_external_book_to_db(book)
            
            # Return external results
            return {
                "success": True,
                "source": "external",
                "books": external_results.get("books", []),
                "local_results": len(local_books) > 0,
                "local_books": local_books[:3] if local_books else []  # Include top 3 local results
            }
            
        except Exception as e:
            logger.error(f"Error in recommendations with external fallback: {e}", exc_info=True)
            return {"success": False, "error": str(e)}

# Singleton instance
_recommendation_service: Optional[RecommendationService] = None

def get_recommendation_service() -> RecommendationService:
    """
    Dependency for injecting the RecommendationService.
    Returns singleton instance.
    """
    global _recommendation_service
    if _recommendation_service is None:
        _recommendation_service = RecommendationService()
    return _recommendation_service
