import os
import psycopg
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from app.core.config import settings

class FavoriteService:
    """
    Service for favorites-related operations.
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
    
    async def create_favorites_table(self):
        """
        Favorites table is already created in the database using db/create_favorite.py.
        This method is kept for compatibility but does not create tables anymore.
        """
        # Tables are already created externally
        print("ℹ️ Favorites table already exists in the database.")
        return {"success": True}
    
    async def add_book_to_favorites(self, user_id: str, isbn13: str):
        """
        Add a book to user's favorites.
        
        Args:
            user_id: ID of the user
            isbn13: ISBN13 of the book to add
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
                
                # Check if book is already in favorites
                cur.execute(
                    """
                    SELECT id FROM favorites
                    WHERE user_id = %s AND isbn13 = %s
                    """,
                    (user_id, isbn13)
                )
                
                existing = cur.fetchone()
                if existing:
                    # Update existing entry
                    cur.execute(
                        """
                        UPDATE favorites
                        SET updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, created_at, updated_at
                        """,
                        (existing[0],)
                    )
                    
                    item = cur.fetchone()
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": "Book updated in favorites",
                        "item": {
                            "id": item[0],
                            "user_id": user_id,
                            "isbn13": isbn13,
                            "created_at": item[1],
                            "updated_at": item[2]
                        }
                    }
                
                # Add new entry
                cur.execute(
                    """
                    INSERT INTO favorites (user_id, isbn13)
                    VALUES (%s, %s)
                    RETURNING id, created_at, updated_at
                    """,
                    (user_id, isbn13)
                )
                
                item = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Book added to favorites",
                    "item": {
                        "id": item[0],
                        "user_id": user_id,
                        "isbn13": isbn13,
                        "created_at": item[1],
                        "updated_at": item[2]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error adding book to favorites: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def remove_book_from_favorites(self, user_id: str, isbn13: str):
        """Remove a book from user's favorites."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM favorites
                    WHERE user_id = %s AND isbn13 = %s
                    RETURNING id
                    """,
                    (user_id, isbn13)
                )
                
                deleted = cur.fetchone()
                if not deleted:
                    return {"success": False, "error": "Book not found in favorites"}
                
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Book removed from favorites"
                }
                
        except Exception as e:
            print(f"❌ Error removing book from favorites: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def update_favorite_item(self, user_id: str, isbn13: str):
        """Update a favorite item."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if item exists
                cur.execute(
                    """
                    SELECT id FROM favorites
                    WHERE user_id = %s AND isbn13 = %s
                    """,
                    (user_id, isbn13)
                )
                
                item = cur.fetchone()
                if not item:
                    return {"success": False, "error": "Book not found in favorites"}
                
                # For now, just update the updated_at timestamp
                # Additional update logic can be added here based on requirements
                update_fields = ["updated_at = CURRENT_TIMESTAMP"]
                params = []
                
                # Add item_id for WHERE clause
                params.append(item[0])                # Execute update
                query = f"""
                UPDATE favorites
                SET {", ".join(update_fields)}
                WHERE id = %s
                RETURNING id, isbn13, created_at, updated_at
                """
                
                cur.execute(query, params)
                updated_item = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Favorite item updated successfully",
                    "item": {
                        "id": updated_item[0],
                        "user_id": user_id,
                        "isbn13": updated_item[1],
                        "created_at": updated_item[2],
                        "updated_at": updated_item[3]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error updating favorite item: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_user_favorites(self, user_id: str):
        """Get user's favorites."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 
                        f.id, 
                        f.isbn13, 
                        f.created_at, 
                        f.updated_at,
                        b.title,
                        b.authors,
                        b.thumbnail,
                        b.average_rating,
                        b.ratings_count,
                        b.simple_categories
                    FROM favorites f
                    JOIN books b ON f.isbn13 = b.isbn13
                    WHERE f.user_id = %s
                    ORDER BY f.updated_at DESC
                    """,
                    (user_id,)
                )
                
                items_data = cur.fetchall()
                items = []
                
                for item in items_data:
                    items.append({
                        "id": item[0],
                        "isbn13": item[1],
                        "created_at": item[2],
                        "updated_at": item[3],
                        "book": {
                            "isbn13": item[1],
                            "title": item[4],
                            "authors": item[5],
                            "image_url": item[6],
                            "average_rating": float(item[7]) if item[7] and str(item[7]).replace('.', '').isdigit() else None,
                            "ratings_count": item[8],
                            "simple_categories": item[9]
                        }
                    })
                
                return {
                    "success": True,
                    "items": items
                }
                
        except Exception as e:
            print(f"❌ Error getting user favorites: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def get_favorites_stats(self, user_id: str):
        """Get favorites statistics."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get total count
                cur.execute(
                    "SELECT COUNT(*) FROM favorites WHERE user_id = %s",
                    (user_id,)
                )
                
                total_favorites = cur.fetchone()[0]
                   
                # Get recent activity grouped by date
                cur.execute(
                    """
                    SELECT 
                        DATE(created_at) AS date,
                        COUNT(*) AS count
                    FROM favorites
                    WHERE user_id = %s
                    GROUP BY DATE(created_at)
                    ORDER BY date DESC
                    LIMIT 30  -- Optional: limit to recent 30 days for performance
                    """,
                    (user_id,)
                )
                
                activity_data = cur.fetchall()
                recent_activity = []
                
                for activity in activity_data:
                    recent_activity.append({
                        "date": activity[0].strftime('%Y-%m-%d') if activity[0] else None,
                        "count": activity[1]
                    })
                
                return {
                    "success": True,
                    "stats": {
                        "total_favorites": total_favorites,
                        "recent_activity": recent_activity
                    }
                }
                
        except Exception as e:
            print(f"❌ Error getting favorites stats: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def is_book_favorited(self, user_id: str, isbn13: str):
        """Check if a book is in user's favorites."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id FROM favorites
                    WHERE user_id = %s AND isbn13 = %s
                    """,
                    (user_id, isbn13)
                )
                
                result = cur.fetchone()
                
                return {
                    "success": True,
                    "is_favorited": result is not None
                }
                
        except Exception as e:
            print(f"❌ Error checking if book is favorited: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

# Dependency to inject the FavoriteService
def get_favorite_service():
    """
    Dependency for injecting the FavoriteService.
    """
    return FavoriteService()
