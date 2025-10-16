from typing import List, Dict, Any, Optional, Tuple, Set
import numpy as np
import logging
from datetime import datetime
from app.core.database import get_db_connection
from app.schemas.book import Book
from sklearn.metrics.pairwise import cosine_similarity
import psycopg
from app.core.config import settings
logger = logging.getLogger(__name__)
import ast

class ContentBasedFilteringService:
    """
    Service for content-based book recommendations using book features.
    """
    def get_db_conn(self):
        """Get database connection."""
        try:
            return psycopg.connect(
                host=settings.DB_HOST,
                dbname=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASS,
                port=settings.DB_PORT
            )
        except Exception as e:
            print(f"❌ Error connecting to DB: {e}")
            return None
    def __init__(self):
        """Initialize the content-based filtering service."""
        pass
    
    async def get_book_features(self, isbn13: str) -> Dict[str, Any]:
        """
        Get the features of a specific book.
        
        Args:
            isbn13: The ISBN13 of the book
            
        Returns:
            Dictionary containing book features
        """
        try:
            async with get_db_connection() as conn:
                query = """
                    SELECT 
                        author_vector, category_vector, emotion_vector,
                        published_year_norm, num_pages_norm
                    FROM book_features
                    WHERE isbn13 = %s
                """
                # Create an async cursor and execute the query
                async with conn.cursor() as cursor:
                    await cursor.execute(query, [isbn13])
                    result = await cursor.fetchone()
                
                if not result:
                    logger.warning(f"No features found for book {isbn13}")
                    return None
                    
                return {
                    "isbn13": isbn13,
                    "author_vector": result['author_vector'],
                    "category_vector": result['category_vector'],
                    "emotion_vector": result['emotion_vector'],
                    "published_year_norm": result['published_year_norm'],
                    "num_pages_norm": result['num_pages_norm']
                }
        except Exception as e:
            logger.error(f"Error getting book features: {str(e)}")
            return None
    
    async def get_similar_books(self, isbn13: str, limit: int = 10, 
                               author_weight: float = 1.0,
                               category_weight: float = 2.0,
                               emotion_weight: float = 3.0,
                               year_weight: float = 0.5,
                               pages_weight: float = 0.5
                               ) -> List[Dict[str, Any]]:
        """
        Get books similar to a specific book based on content features.
        
        Args:
            isbn13: The ISBN13 of the book
            limit: Maximum number of similar books to return
            author_weight: Weight for author similarity
            category_weight: Weight for category similarity
            emotion_weight: Weight for emotion similarity
            year_weight: Weight for published year similarity
            pages_weight: Weight for number of pages similarity
            
        Returns:
            List of similar books with similarity scores
        """
        try:
            # Get features of the reference book
            reference_features = await self.get_book_features(isbn13)
            if not reference_features:
                logger.warning(f"Could not find features for book {isbn13}")
                return []
            
            # Get book data
            async with get_db_connection() as conn:
                query = """
                    SELECT 
                        b.isbn13, b.title, b.authors, b.thumbnail,
                        bf.author_vector, bf.category_vector, bf.emotion_vector,
                        bf.published_year_norm, bf.num_pages_norm
                    FROM books b
                    JOIN book_features bf ON b.isbn13 = bf.isbn13
                    WHERE b.isbn13 != %s
                    LIMIT 1000
                """
                
                async with conn.cursor() as cursor:
                    await cursor.execute(query, [isbn13])
                    books = await cursor.fetchall()
            
            # Calculate similarities
            similar_books = []
            
            for book in books:
                # Skip if missing features
                if not all([
                    book['author_vector'], 
                    book['category_vector'],
                    book['emotion_vector']
                ]):
                    continue
                
                # Calculate individual feature similarities
                author_sim = self._cosine_similarity(
                    reference_features['author_vector'],
                    book['author_vector']
                ) * author_weight
                
                category_sim = self._cosine_similarity(
                    reference_features['category_vector'],
                    book['category_vector']
                ) * category_weight
                
                emotion_sim = self._cosine_similarity(
                    reference_features['emotion_vector'],
                    book['emotion_vector']
                ) * emotion_weight
                
                # Calculate year and pages similarity if available
                year_sim = 0.0
                if reference_features['published_year_norm'] is not None and book['published_year_norm'] is not None:
                    year_sim = (1 - abs(reference_features['published_year_norm'] - book['published_year_norm'])) * year_weight
                
                pages_sim = 0.0
                if reference_features['num_pages_norm'] is not None and book['num_pages_norm'] is not None:
                    pages_sim = (1 - abs(reference_features['num_pages_norm'] - book['num_pages_norm'])) * pages_weight
                
                # Calculate weighted total similarity
                total_weight = author_weight + category_weight + emotion_weight
                if reference_features['published_year_norm'] is not None and book['published_year_norm'] is not None:
                    total_weight += year_weight
                if reference_features['num_pages_norm'] is not None and book['num_pages_norm'] is not None:
                    total_weight += pages_weight
                
                total_sim = (author_sim + category_sim + emotion_sim + year_sim + pages_sim) / total_weight
                
                similar_books.append({
                    "isbn13": book['isbn13'],
                    "title": book['title'],
                    "authors": book['authors'],
                    "thumbnail": book['thumbnail'],
                    "similarity": float(total_sim),
                    "feature_scores": {
                        "author_similarity": float(author_sim / author_weight),
                        "category_similarity": float(category_sim / category_weight),
                        "emotion_similarity": float(emotion_sim / emotion_weight),
                        "year_similarity": float(year_sim / year_weight) if year_weight > 0 else 0,
                        "pages_similarity": float(pages_sim / pages_weight) if pages_weight > 0 else 0
                    }
                })
            
            # Sort by similarity and take top 'limit' results
            similar_books.sort(key=lambda x: x["similarity"], reverse=True)
            return similar_books[:limit]
            
        except Exception as e:
            logger.error(f"Error getting similar books: {str(e)}")
            return []
    
    async def get_personalized_recommendations(
        self, user_id: str, limit: int = 10, 
    ) -> List[Dict[str, Any]]:
        """
        Get personalized book recommendations for a user based on their reading history.
        
        Args:
            user_id: The ID of the user
            limit: Maximum number of recommendations to return
            author_weight: Weight for author similarity
            category_weight: Weight for category similarity
            emotion_weight: Weight for emotion similarity
            Returns:
                List of recommended books with similarity scores
            """
        try:
            conn = self.get_db_conn()
            if not conn:
                logger.error("Database connection failed")
                return []
            with conn.cursor() as cur:
                query = """
                    SELECT b.isbn13, b.embedding
                    FROM favorites f
                    JOIN book_embeddings_v2 b ON f.isbn13 = b.isbn13
                    WHERE f.user_id = %s
                    ORDER BY f.updated_at DESC
                """
                cur.execute(query, (user_id,))
                rows = cur.fetchall()
                if not rows:
                    logger.warning(f"No favorite books found for user {user_id}")
                    return []
                print("Embedding sample:", type(rows[0][1]), len(rows[0][1]), rows[0][1][:5])

                avg_embedding = self.average_embedding(rows)
                if avg_embedding is None:
                    logger.warning(f"No valid embeddings to calculate average for user {user_id}")
                    return []  
                query = """
                   SELECT b.isbn13, b.title, b.authors, b.thumbnail, 
                          1 - (be.embedding <=> %s::vector) AS score,
                          COALESCE(b.average_rating, 0) AS rating
                    FROM book_embeddings_v2 be
                    JOIN books b ON be.isbn13 = b.isbn13
                    ORDER BY be.embedding <=> %s::vector
                    LIMIT %s
                """             
                cur.execute(query, (avg_embedding, avg_embedding, limit))
                rows = cur.fetchall()
                if not rows:
                    logger.warning(f"No recommendations found for user {user_id}")
                    return []
                columns = [desc[0] for desc in cur.description]  # lấy tên cột
                rows_dict = [dict(zip(columns, row)) for row in rows]
                return rows_dict

        except Exception as e:
            logger.error(f"Error getting personalized recommendations: {str(e)}")
            return []

    def average_embedding(self, rows):
        embeddings = []

        for row in rows:
            emb = row[1]
            if emb is None:
                continue
            if isinstance(emb, str):
                try:
                    emb = ast.literal_eval(emb)  # Convert string to list[float]
                except Exception as e:
                    print(f"⚠️ Failed to parse embedding: {e}")
                    continue
            # Ép kiểu chắc chắn về float
            emb = [float(x) for x in emb]
            embeddings.append(emb)

        if not embeddings:
            return None

        embeddings_array = np.array(embeddings, dtype=float)
        avg_vector = np.mean(embeddings_array, axis=0)
        return avg_vector.tolist()

    def _calculate_user_profile(self, user_books, book_features):
        """
        Calculate user profile based on weighted average of book features.
        
        Args:
            user_books: List of user's rated books with ratings
            book_features: Dictionary mapping ISBN13 to book features
            
        Returns:
            User profile as dictionary of feature vectors
        """
        try:
            # Initialize profile vectors
            author_vectors = []
            category_vectors = []
            emotion_vectors = []
            weights = []
            
            # Add features from each rated book
            for book in user_books:
                isbn13 = book['isbn13']
                rating = book['rating']
                
                if isbn13 in book_features:
                    features = book_features[isbn13]
                    
                    # Use rating as weight (normalized to [0, 1])
                    weight = (rating - 1) / 4  # Assuming ratings range from 1 to 5
                    
                    author_vectors.append(features['author_vector'])
                    category_vectors.append(features['category_vector'])
                    emotion_vectors.append(features['emotion_vector'])
                    weights.append(weight)
            
            if not weights:
                return None
                
            # Convert to numpy arrays
            author_vectors = np.array(author_vectors)
            category_vectors = np.array(category_vectors)
            emotion_vectors = np.array(emotion_vectors)
            weights = np.array(weights).reshape(-1, 1)  # reshape for broadcasting
            
            # Calculate weighted averages
            weighted_author = np.sum(author_vectors * weights, axis=0) / np.sum(weights)
            weighted_category = np.sum(category_vectors * weights, axis=0) / np.sum(weights)
            weighted_emotion = np.sum(emotion_vectors * weights, axis=0) / np.sum(weights)
            
            # Ensure normalized vectors
            if np.sum(weighted_author) > 0:
                weighted_author = weighted_author / np.sum(weighted_author)
            if np.sum(weighted_category) > 0:
                weighted_category = weighted_category / np.sum(weighted_category)
            if np.sum(weighted_emotion) > 0:
                weighted_emotion = weighted_emotion / np.sum(weighted_emotion)
            
            return {
                "author_vector": weighted_author,
                "category_vector": weighted_category,
                "emotion_vector": weighted_emotion
            }
            
        except Exception as e:
            logger.error(f"Error calculating user profile: {str(e)}")
            return None
    
    def _cosine_similarity(self, vec1, vec2):
        """
        Calculate cosine similarity between two vectors.
        
        Args:
            vec1: First vector
            vec2: Second vector
            
        Returns:
            Cosine similarity (between 0 and 1)
        """
        try:
            # Handle empty vectors
            if np.sum(vec1) == 0 or np.sum(vec2) == 0:
                return 0
                
            # Convert to numpy arrays if not already
            vec1 = np.array(vec1).flatten()
            vec2 = np.array(vec2).flatten()
            
            # Calculate cosine similarity using sklearn
            sim = cosine_similarity(vec1.reshape(1, -1), vec2.reshape(1, -1))[0, 0]
            return float(sim)
        except Exception as e:
            logger.error(f"Error calculating cosine similarity: {str(e)}")
            return 0.0

# Factory function for dependency injection
_content_based_service = None

def get_content_based_service() -> ContentBasedFilteringService:
    """Get or create a ContentBasedFilteringService instance."""
    global _content_based_service
    if _content_based_service is None:
        _content_based_service = ContentBasedFilteringService()
    return _content_based_service