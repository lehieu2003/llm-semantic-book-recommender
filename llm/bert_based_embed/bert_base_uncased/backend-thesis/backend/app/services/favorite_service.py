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
    
    async def add_book_to_favorites(self, user_id: str, isbn13: str, tags: Optional[List[str]] = None, notes: Optional[str] = None):
        """
        Add a book to user's favorites.
        
        Args:
            user_id: ID of the user
            isbn13: ISBN13 of the book to add
            tags: Optional list of tags (defaults to None)
            notes: Optional notes (defaults to None)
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
                        SET tags = %s, notes = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, tags, notes, created_at, updated_at
                        """,
                        (tags, notes, existing[0])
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
                            "tags": item[1],
                            "notes": item[2],
                            "created_at": item[3],
                            "updated_at": item[4]
                        }
                    }
                
                # Add new entry
                cur.execute(
                    """
                    INSERT INTO favorites (user_id, isbn13, tags, notes)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, tags, notes, created_at, updated_at
                    """,
                    (user_id, isbn13, tags, notes)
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
                        "tags": item[1],
                        "notes": item[2],
                        "created_at": item[3],
                        "updated_at": item[4]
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
    
    async def update_favorite_item(self, user_id: str, isbn13: str, tags: Optional[List[str]] = None, notes: Optional[str] = None):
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
                
                # Build update query
                update_fields = []
                params = []
                
                if tags is not None:
                    update_fields.append("tags = %s")
                    params.append(tags)
                
                if notes is not None:
                    update_fields.append("notes = %s")
                    params.append(notes)
                
                if not update_fields:
                    return {"success": False, "error": "No fields to update"}
                
                # Add updated_at
                update_fields.append("updated_at = CURRENT_TIMESTAMP")
                
                # Add item_id for WHERE clause
                params.append(item[0])
                
                # Execute update
                query = f"""
                UPDATE favorites
                SET {", ".join(update_fields)}
                WHERE id = %s
                RETURNING id, isbn13, tags, notes, created_at, updated_at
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
                        "tags": updated_item[2],
                        "notes": updated_item[3],
                        "created_at": updated_item[4],
                        "updated_at": updated_item[5]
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
                        f.tags, 
                        f.notes, 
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
                        "tags": item[2],
                        "notes": item[3],
                        "created_at": item[4],
                        "updated_at": item[5],
                        "book": {
                            "isbn13": item[1],
                            "title": item[6],
                            "authors": item[7],
                            "image_url": item[8],
                            "average_rating": float(item[9]) if item[9] else None,
                            "ratings_count": item[10],
                            "simple_categories": item[11]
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
    
    async def get_popular_favorite_tags(self, user_id: str):
        """Get popular favorite tags for a user."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 
                        UNNEST(tags) as tag,
                        COUNT(*) as count
                    FROM favorites
                    WHERE user_id = %s AND tags IS NOT NULL
                    GROUP BY tag
                    ORDER BY count DESC
                    LIMIT 10
                    """,
                    (user_id,)
                )
                
                tags_data = cur.fetchall()
                tags = []
                
                for tag in tags_data:
                    tags.append({
                        "tag": tag[0],
                        "count": tag[1]
                    })
                
                return {
                    "success": True,
                    "tags": tags
                }
                
        except Exception as e:
            print(f"❌ Error getting popular favorite tags: {e}")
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
                
                # Get popular tags
                cur.execute(
                    """
                    SELECT 
                        UNNEST(tags) as tag,
                        COUNT(*) as count
                    FROM favorites
                    WHERE user_id = %s AND tags IS NOT NULL
                    GROUP BY tag
                    ORDER BY count DESC
                    LIMIT 5
                    """,
                    (user_id,)
                )
                
                tags_data = cur.fetchall()
                popular_tags = []
                
                for tag in tags_data:
                    popular_tags.append({
                        "tag": tag[0],
                        "count": tag[1]
                    })
                
                return {
                    "success": True,
                    "stats": {
                        "total_favorites": total_favorites,
                        "popular_tags": popular_tags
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
