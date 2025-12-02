from typing import Dict, Any
import numpy as np
import logging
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