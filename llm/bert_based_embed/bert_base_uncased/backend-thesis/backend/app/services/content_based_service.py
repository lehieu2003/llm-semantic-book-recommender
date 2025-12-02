from typing import Dict, Any, List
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

    async def get_personalized_recommendations(
        self, user_id: str, limit: int = 10, 
    ) -> List[Dict[str, Any]]:
        try:
            conn = self.get_db_conn()
            if not conn:
                logger.error("Database connection failed")
                return []
            with conn.cursor() as cur:
                query = """
                    SELECT b.isbn13, b.embedding
                    FROM favorites f
                    JOIN book_embeddings b ON f.isbn13 = b.isbn13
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
                   SELECT b.isbn13, b.title, b.authors, b.thumbnail, b.categories,
                          1 - (be.embedding <=> %s::vector) AS score,
                          b.average_rating
                    FROM book_embeddings be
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