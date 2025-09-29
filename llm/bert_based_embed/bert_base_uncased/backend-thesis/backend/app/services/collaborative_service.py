from typing import List, Dict, Any, Optional, Tuple, Set
import numpy as np
import logging
from datetime import datetime
from app.core.database import get_db_connection
from app.schemas.book import Book

logger = logging.getLogger(__name__)

class CollaborativeFilteringService:
    """
    Service for collaborative filtering based book recommendations.
    Supports both item-based and user-based collaborative filtering.
    """
    
    def __init__(self):
        """Initialize the collaborative filtering service."""
        pass
    
    async def get_item_based_recommendations(self, isbn13: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get book recommendations based on item-item similarity.
        
        Args:
            isbn13: The ISBN13 of the book
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended books with similarity scores
        """
        try:
            conn = await get_db_connection()
            query = """
                SELECT s.isbn13_2, s.similarity, b.title, b.authors, b.thumbnail, b.description
                FROM item_similarity s
                JOIN books b ON s.isbn13_2 = b.isbn13
                WHERE s.isbn13_1 = $1
                ORDER BY s.similarity DESC
                LIMIT $2
            """
            
            results = await conn.fetch(query, isbn13, limit)
            
            recommendations = []
            for row in results:
                recommendations.append({
                    "isbn13": row['isbn13_2'],
                    "similarity": row['similarity'],
                    "title": row['title'],
                    "authors": row['authors'],
                    "thumbnail": row['thumbnail'],
                    "description": row['description']
                })
            
            return recommendations
        except Exception as e:
            logger.error(f"Error getting item-based recommendations: {str(e)}")
            return []
    
    async def get_user_based_recommendations(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get personalized book recommendations based on user-user similarity.
        
        Args:
            user_id: The ID of the user
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended books with similarity scores
        """
        try:
            conn = await get_db_connection()
            
            # First, get similar users
            query = """
                SELECT s.user_id_2, s.similarity
                FROM user_similarity s
                WHERE s.user_id_1 = $1
                ORDER BY s.similarity DESC
                LIMIT 50
            """
            
            similar_users = await conn.fetch(query, user_id)
            
            if not similar_users:
                logger.warning(f"No similar users found for user {user_id}")
                return []
            
            # Get books rated by similar users that the target user hasn't rated
            user_rated_books_query = """
                SELECT isbn13
                FROM ratings
                WHERE user_id = $1
            """
            
            user_rated_books = await conn.fetch(user_rated_books_query, user_id)
            user_rated_isbns = {row['isbn13'] for row in user_rated_books}
            
            # Get recommendations from similar users
            recommendations_dict = {}
            
            for similar_user in similar_users:
                similar_user_id = similar_user['user_id_2']
                user_similarity = similar_user['similarity']
                
                # Get books rated highly by the similar user
                rated_books_query = """
                    SELECT r.isbn13, r.rating, b.title, b.authors, b.thumbnail, b.description
                    FROM ratings r
                    JOIN books b ON r.isbn13 = b.isbn13
                    WHERE r.user_id = $1 AND r.rating >= 4.0
                    ORDER BY r.rating DESC
                """
                
                rated_books = await conn.fetch(rated_books_query, similar_user_id)
                
                for book in rated_books:
                    isbn13 = book['isbn13']
                    
                    # Skip books the target user has already rated
                    if isbn13 in user_rated_isbns:
                        continue
                    
                    # Calculate weighted rating based on user similarity
                    weighted_similarity = user_similarity * book['rating'] / 5.0
                    
                    # Add to recommendations dict or update if already exists with better score
                    if isbn13 not in recommendations_dict or weighted_similarity > recommendations_dict[isbn13]['similarity']:
                        recommendations_dict[isbn13] = {
                            "isbn13": isbn13,
                            "similarity": weighted_similarity,
                            "title": book['title'],
                            "authors": book['authors'],
                            "thumbnail": book['thumbnail'],
                            "description": book['description']
                        }
            
            # Convert dict to list and sort by similarity
            recommendations = list(recommendations_dict.values())
            recommendations.sort(key=lambda x: x['similarity'], reverse=True)
            
            return recommendations[:limit]
        except Exception as e:
            logger.error(f"Error getting user-based recommendations: {str(e)}")
            return []
    
    async def add_user_rating(self, user_id: str, isbn13: str, rating: float, source: str = "explicit") -> bool:
        """
        Add a user rating for a book.
        
        Args:
            user_id: The ID of the user
            isbn13: The ISBN13 of the book
            rating: Rating value (1-5)
            source: Source of the rating (explicit, implicit_bookshelf, implicit_favorite)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            conn = await get_db_connection()
            
            # Set weight based on source
            weight = 2.0 if source == "explicit" else 1.0
            
            # Insert or update rating
            query = """
                INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $6)
                ON CONFLICT (user_id, isbn13, rating_source) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    weight = EXCLUDED.weight,
                    updated_at = EXCLUDED.updated_at
            """
            
            await conn.execute(query, user_id, isbn13, rating, source, weight, datetime.now())
            return True
        except Exception as e:
            logger.error(f"Error adding user rating: {str(e)}")
            return False
    
    async def sync_implicit_ratings(self) -> bool:
        """
        Sync implicit ratings from user interactions (bookshelf, favorites).
        
        Returns:
            True if successful, False otherwise
        """
        try:
            conn = await get_db_connection()
            
            # Sync ratings from bookshelf statuses
            bookshelf_query = """
                INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                SELECT 
                    user_id, 
                    isbn13, 
                    CASE
                        WHEN personal_rating IS NOT NULL THEN personal_rating
                        WHEN status = 'read' THEN 4.0
                        WHEN status = 'currently_reading' THEN 3.0
                        WHEN status = 'want_to_read' THEN 1.0
                        ELSE 0.0
                    END as rating,
                    CASE
                        WHEN personal_rating IS NOT NULL THEN 'explicit_bookshelf'
                        ELSE 'implicit_bookshelf'
                    END as rating_source,
                    CASE
                        WHEN personal_rating IS NOT NULL THEN 2.0
                        ELSE 1.0
                    END as weight,
                    created_at,
                    updated_at
                FROM bookshelf
                ON CONFLICT (user_id, isbn13, rating_source) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    weight = EXCLUDED.weight,
                    updated_at = EXCLUDED.updated_at
            """
            
            await conn.execute(bookshelf_query)
            
            # Sync ratings from favorites
            favorites_query = """
                INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                SELECT 
                    user_id,
                    isbn13,
                    5.0 as rating,
                    'implicit_favorite' as rating_source,
                    1.0 as weight,
                    created_at,
                    updated_at
                FROM favorites
                ON CONFLICT (user_id, isbn13, rating_source) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    updated_at = EXCLUDED.updated_at
            """
            
            await conn.execute(favorites_query)
            
            return True
        except Exception as e:
            logger.error(f"Error syncing implicit ratings: {str(e)}")
            return False
    
    async def get_popular_books(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get popular books based on ratings.
        
        Args:
            limit: Maximum number of books to return
            
        Returns:
            List of popular books with average ratings
        """
        try:
            conn = await get_db_connection()
            query = """
                SELECT 
                    r.isbn13,
                    b.title,
                    b.authors,
                    b.thumbnail,
                    b.description,
                    AVG(r.rating * r.weight) / AVG(r.weight) as avg_rating,
                    COUNT(DISTINCT r.user_id) as num_ratings
                FROM ratings r
                JOIN books b ON r.isbn13 = b.isbn13
                GROUP BY r.isbn13, b.title, b.authors, b.thumbnail, b.description
                HAVING COUNT(DISTINCT r.user_id) >= 5
                ORDER BY avg_rating DESC, num_ratings DESC
                LIMIT $1
            """
            
            results = await conn.fetch(query, limit)
            
            popular_books = []
            for row in results:
                popular_books.append({
                    "isbn13": row['isbn13'],
                    "title": row['title'],
                    "authors": row['authors'],
                    "thumbnail": row['thumbnail'],
                    "description": row['description'],
                    "average_rating": float(row['avg_rating']),
                    "num_ratings": row['num_ratings']
                })
            
            return popular_books
        except Exception as e:
            logger.error(f"Error getting popular books: {str(e)}")
            return []

# Factory function for dependency injection
_collaborative_service = None

def get_collaborative_service() -> CollaborativeFilteringService:
    """Get or create a CollaborativeFilteringService instance."""
    global _collaborative_service
    if _collaborative_service is None:
        _collaborative_service = CollaborativeFilteringService()
    return _collaborative_service