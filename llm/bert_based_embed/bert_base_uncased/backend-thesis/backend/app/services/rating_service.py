import psycopg
from datetime import datetime
from typing import List, Dict, Any, Optional

from app.core.config import settings


class RatingService:
    """
    Service for rating-related operations.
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
    
    async def rate_book(self, user_id: str, isbn13: str, rating: float, rating_source: str = "user"):
        """
        Rate a book by a user.
        
        Args:
            user_id: ID of the user
            isbn13: ISBN13 of the book to rate
            rating: Rating value (1.0 to 5.0)
            rating_source: Source of the rating (default: "user")
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if book exists
                cur.execute(
                    "SELECT title FROM books WHERE isbn13 = %s",
                    (isbn13,)
                )
                
                if not cur.fetchone():
                    return {"success": False, "error": "Book not found"}
                
                # Check if user already rated this book with the same source
                cur.execute(
                    """
                    SELECT id FROM ratings
                    WHERE user_id = %s AND isbn13 = %s AND rating_source = %s
                    """,
                    (user_id, isbn13, rating_source)
                )
                
                existing = cur.fetchone()
                if existing:
                    # Update existing rating
                    cur.execute(
                        """
                        UPDATE ratings
                        SET rating = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, user_id, isbn13, rating, rating_source, weight, created_at, updated_at
                        """,
                        (rating, existing[0])
                    )
                    
                    updated_rating = cur.fetchone()
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": "Rating updated successfully",
                        "rating": {
                            "id": updated_rating[0],
                            "user_id": updated_rating[1],
                            "isbn13": updated_rating[2],
                            "rating": float(updated_rating[3]),
                            "rating_source": updated_rating[4],
                            "weight": float(updated_rating[5]),
                            "created_at": updated_rating[6],
                            "updated_at": updated_rating[7]
                        }
                    }
                else:
                    # Create new rating
                    cur.execute(
                        """
                        INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                        RETURNING id, user_id, isbn13, rating, rating_source, weight, created_at, updated_at
                        """,
                        (user_id, isbn13, rating, rating_source, 1.0)
                    )
                    
                    new_rating = cur.fetchone()
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": "Rating created successfully",
                        "rating": {
                            "id": new_rating[0],
                            "user_id": new_rating[1],
                            "isbn13": new_rating[2],
                            "rating": float(new_rating[3]),
                            "rating_source": new_rating[4],
                            "weight": float(new_rating[5]),
                            "created_at": new_rating[6],
                            "updated_at": new_rating[7]
                        }
                    }
                    
        except Exception as e:
            conn.rollback()
            return {"success": False, "error": f"Failed to rate book: {str(e)}"}
        finally:
            conn.close()
    
    async def get_user_rating(self, user_id: str, isbn13: str, rating_source: str = "user"):
        """
        Get a user's rating for a specific book.
        
        Args:
            user_id: ID of the user
            isbn13: ISBN13 of the book
            rating_source: Source of the rating (default: "user")
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, user_id, isbn13, rating, rating_source, weight, created_at, updated_at
                    FROM ratings
                    WHERE user_id = %s AND isbn13 = %s AND rating_source = %s
                    """,
                    (user_id, isbn13, rating_source)
                )
                
                rating_data = cur.fetchone()
                
                if rating_data:
                    return {
                        "success": True,
                        "has_rating": True,
                        "rating": {
                            "id": rating_data[0],
                            "user_id": rating_data[1],
                            "isbn13": rating_data[2],
                            "rating": float(rating_data[3]),
                            "rating_source": rating_data[4],
                            "weight": float(rating_data[5]),
                            "created_at": rating_data[6],
                            "updated_at": rating_data[7]
                        }
                    }
                else:
                    return {
                        "success": True,
                        "has_rating": False,
                        "rating": None
                    }
                    
        except Exception as e:
            return {"success": False, "error": f"Failed to get user rating: {str(e)}"}
        finally:
            conn.close()
    
    async def get_book_ratings_with_user_details(self, isbn13: str, limit: int = 100, offset: int = 0):
        """
        Get all ratings for a specific book with user details.
        
        Args:
            isbn13: ISBN13 of the book
            limit: Maximum number of ratings to return
            offset: Number of ratings to skip
            
        Returns:
            Dictionary with book ratings and user details
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if book exists
                cur.execute(
                    "SELECT title, authors FROM books WHERE isbn13 = %s",
                    (isbn13,)
                )
                
                book_info = cur.fetchone()
                if not book_info:
                    return {"success": False, "error": "Book not found"}
                
                # Get ratings with user details
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.isbn13, r.rating, r.rating_source, r.weight, 
                           r.created_at, r.updated_at, u.username, u.email, 
                           COALESCE(u.avatar_url, '/static/avatars/default.png') as user_avatar
                    FROM ratings r
                    JOIN users u ON r.user_id = u.user_id
                    WHERE r.isbn13 = %s
                    ORDER BY r.created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (isbn13, limit, offset)
                )
                
                ratings_data = cur.fetchall()
                
                # Get total count and average rating
                cur.execute(
                    """
                    SELECT COUNT(*), AVG(rating)
                    FROM ratings
                    WHERE isbn13 = %s
                    """,
                    (isbn13,)
                )
                
                stats = cur.fetchone()
                total_ratings = stats[0] if stats else 0
                average_rating = float(stats[1]) if stats and stats[1] else None
                
                ratings = []
                for rating_data in ratings_data:
                    ratings.append({
                        "id": rating_data[0],
                        "user_id": rating_data[1],
                        "isbn13": rating_data[2],
                        "rating": float(rating_data[3]),
                        "rating_source": rating_data[4],
                        "weight": float(rating_data[5]),
                        "created_at": rating_data[6],
                        "updated_at": rating_data[7],
                        "username": rating_data[8],
                        "user_email": rating_data[9],
                        "user_avatar": rating_data[10]
                    })
                
                return {
                    "success": True,
                    "isbn13": isbn13,
                    "book_title": book_info[0],
                    "book_author": book_info[1],
                    "total_ratings": total_ratings,
                    "average_rating": average_rating,
                    "ratings": ratings
                }
                
        except Exception as e:
            return {"success": False, "error": f"Failed to get book ratings: {str(e)}"}
        finally:
            conn.close()
    
    async def get_user_ratings(self, user_id: str, limit: int = 100, offset: int = 0):
        """
        Get all ratings by a specific user.
        
        Args:
            user_id: ID of the user
            limit: Maximum number of ratings to return
            offset: Number of ratings to skip
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get ratings with book information
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.isbn13, r.rating, r.rating_source, r.weight, 
                           r.created_at, r.updated_at, b.title, b.authors 
                    FROM ratings r
                    JOIN books b ON r.isbn13 = b.isbn13
                    WHERE r.user_id = %s
                    ORDER BY r.created_at DESC
                    LIMIT %s OFFSET %s
                    """,
                    (user_id, limit, offset)
                )
                
                ratings_data = cur.fetchall()
                
                # Get total count
                cur.execute(
                    "SELECT COUNT(*) FROM ratings WHERE user_id = %s",
                    (user_id,)
                )
                
                total_ratings = cur.fetchone()[0]
                
                ratings = []
                for rating_data in ratings_data:
                    ratings.append({
                        "id": rating_data[0],
                        "user_id": rating_data[1],
                        "isbn13": rating_data[2],
                        "rating": float(rating_data[3]),
                        "rating_source": rating_data[4],
                        "weight": float(rating_data[5]),
                        "created_at": rating_data[6],
                        "updated_at": rating_data[7],
                        "book_title": rating_data[8],
                        "book_author": rating_data[9]
                    })
                
                return {
                    "success": True,
                    "user_id": user_id,
                    "total_ratings": total_ratings,
                    "ratings": ratings
                }
                
        except Exception as e:
            return {"success": False, "error": f"Failed to get user ratings: {str(e)}"}
        finally:
            conn.close()
    
    async def delete_rating(self, user_id: str, isbn13: str, rating_source: str = "user"):
        """
        Delete a user's rating for a book.
        
        Args:
            user_id: ID of the user
            isbn13: ISBN13 of the book
            rating_source: Source of the rating (default: "user")
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM ratings
                    WHERE user_id = %s AND isbn13 = %s AND rating_source = %s
                    RETURNING id
                    """,
                    (user_id, isbn13, rating_source)
                )
                
                deleted_rating = cur.fetchone()
                
                if deleted_rating:
                    conn.commit()
                    return {
                        "success": True,
                        "message": "Rating deleted successfully"
                    }
                else:
                    return {
                        "success": False,
                        "error": "Rating not found"
                    }
                    
        except Exception as e:
            conn.rollback()
            return {"success": False, "error": f"Failed to delete rating: {str(e)}"}
        finally:
            conn.close()


# Dependency function to get rating service
def get_rating_service() -> RatingService:
    """Get rating service instance."""
    return RatingService()
