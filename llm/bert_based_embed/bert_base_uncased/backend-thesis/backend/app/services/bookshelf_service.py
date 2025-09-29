import os
import psycopg
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from app.core.config import settings

class BookshelfService:
    """
    Service for bookshelf-related operations.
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
    
    async def create_bookshelf_table(self):
        """
        Bookshelf tables are already created in the database using db/create_bookshelf.py.
        This method is kept for compatibility but does not create tables anymore.
        """
        # Tables are already created externally
        print("ℹ️ Bookshelf table already exists in the database.")
        return {"success": True}
        

    
    async def add_book_to_bookshelf(self, user_id: str, isbn13: str, status: str = 'want_to_read', notes: Optional[str] = None, personal_rating: Optional[float] = None):
        """Add a book to user's bookshelf."""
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
                
                # Check if book is already in bookshelf
                cur.execute(
                    """
                    SELECT id, status FROM bookshelf 
                    WHERE user_id = %s AND isbn13 = %s
                    """,
                    (user_id, isbn13)
                )
                
                existing = cur.fetchone()
                if existing:
                    # Update existing entry
                    cur.execute(
                        """
                        UPDATE bookshelf
                        SET status = %s, notes = %s, personal_rating = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id, status, notes, personal_rating, added_at, updated_at
                        """,
                        (status, notes, personal_rating, existing[0])
                    )
                    
                    item = cur.fetchone()
                    conn.commit()
                    
                    return {
                        "success": True,
                        "message": f"Book updated in bookshelf with status: {status}",
                        "item": {
                            "id": item[0],
                            "user_id": user_id,
                            "isbn13": isbn13,
                            "status": item[1],
                            "notes": item[2],
                            "personal_rating": float(item[3]) if item[3] else None,
                            "added_at": item[4],
                            "updated_at": item[5]
                        }
                    }
                
                # Add new entry
                cur.execute(
                    """
                    INSERT INTO bookshelf (user_id, isbn13, status, notes, personal_rating)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, status, notes, personal_rating, added_at, updated_at
                    """,
                    (user_id, isbn13, status, notes, personal_rating)
                )
                
                item = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": f"Book added to bookshelf with status: {status}",
                    "item": {
                        "id": item[0],
                        "user_id": user_id,
                        "isbn13": isbn13,
                        "status": item[1],
                        "notes": item[2],
                        "personal_rating": float(item[3]) if item[3] else None,
                        "added_at": item[4],
                        "updated_at": item[5]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error adding book to bookshelf: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def remove_book_from_bookshelf(self, user_id: str, isbn13: str):
        """Remove a book from user's bookshelf."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM bookshelf
                    WHERE user_id = %s AND isbn13 = %s
                    RETURNING id
                    """,
                    (user_id, isbn13)
                )
                
                deleted = cur.fetchone()
                if not deleted:
                    return {"success": False, "error": "Book not found in bookshelf"}
                
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Book removed from bookshelf"
                }
                
        except Exception as e:
            print(f"❌ Error removing book from bookshelf: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def update_bookshelf_item(self, user_id: str, isbn13: str, status: Optional[str] = None, notes: Optional[str] = None, personal_rating: Optional[float] = None):
        """Update a bookshelf item."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Check if item exists
                cur.execute(
                    """
                    SELECT id FROM bookshelf
                    WHERE user_id = %s AND isbn13 = %s
                    """,
                    (user_id, isbn13)
                )
                
                item = cur.fetchone()
                if not item:
                    return {"success": False, "error": "Book not found in bookshelf"}
                
                # Build update query
                update_fields = []
                params = []
                
                if status is not None:
                    update_fields.append("status = %s")
                    params.append(status)
                
                if notes is not None:
                    update_fields.append("notes = %s")
                    params.append(notes)
                
                if personal_rating is not None:
                    update_fields.append("personal_rating = %s")
                    params.append(personal_rating)
                
                if not update_fields:
                    return {"success": False, "error": "No fields to update"}
                
                # Add updated_at
                update_fields.append("updated_at = CURRENT_TIMESTAMP")
                
                # Add item_id for WHERE clause
                params.append(item[0])
                
                # Execute update
                query = f"""
                UPDATE bookshelf
                SET {", ".join(update_fields)}
                WHERE id = %s
                RETURNING id, isbn13, status, notes, personal_rating, added_at, updated_at
                """
                
                cur.execute(query, params)
                updated_item = cur.fetchone()
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Bookshelf item updated successfully",
                    "item": {
                        "id": updated_item[0],
                        "user_id": user_id,
                        "isbn13": updated_item[1],
                        "status": updated_item[2],
                        "notes": updated_item[3],
                        "personal_rating": float(updated_item[4]) if updated_item[4] else None,
                        "added_at": updated_item[5],
                        "updated_at": updated_item[6]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error updating bookshelf item: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_user_bookshelf(self, user_id: str, status: Optional[str] = None):
        """Get user's bookshelf."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Build query
                query = """
                SELECT 
                    bs.id, 
                    bs.isbn13, 
                    bs.status, 
                    bs.notes, 
                    bs.personal_rating, 
                    bs.added_at, 
                    bs.updated_at,
                    b.title,
                    b.authors,
                    b.thumbnail,
                    b.average_rating,
                    b.ratings_count,
                    b.simple_categories
                FROM bookshelf bs
                JOIN books b ON bs.isbn13 = b.isbn13
                WHERE bs.user_id = %s
                """
                
                params = [user_id]
                
                if status:
                    query += " AND bs.status = %s"
                    params.append(status)
                
                query += " ORDER BY bs.updated_at DESC"
                
                cur.execute(query, params)
                items_data = cur.fetchall()
                items = []
                
                for item in items_data:
                    items.append({
                        "id": item[0],
                        "isbn13": item[1],
                        "status": item[2],
                        "notes": item[3],
                        "personal_rating": float(item[4]) if item[4] else None,
                        "added_at": item[5],
                        "updated_at": item[6],
                        "book": {
                            "isbn13": item[1],
                            "title": item[7],
                            "authors": item[8],
                            "image_url": item[9],
                            "average_rating": float(item[10]) if item[10] else None,
                            "ratings_count": item[11],
                            "simple_categories": item[12]
                        }
                    })
                
                return {
                    "success": True,
                    "items": items
                }
                
        except Exception as e:
            print(f"❌ Error getting user bookshelf: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_bookshelf_stats(self, user_id: str):
        """Get bookshelf statistics."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get total count
                cur.execute(
                    "SELECT COUNT(*) FROM bookshelf WHERE user_id = %s",
                    (user_id,)
                )
                
                total_books = cur.fetchone()[0]
                
                # Get count by status
                cur.execute(
                    """
                    SELECT status, COUNT(*) 
                    FROM bookshelf 
                    WHERE user_id = %s 
                    GROUP BY status
                    """,
                    (user_id,)
                )
                
                status_data = cur.fetchall()
                status_counts = {}
                
                for status in status_data:
                    status_counts[status[0]] = status[1]
                
                # Get average rating
                cur.execute(
                    """
                    SELECT AVG(personal_rating) 
                    FROM bookshelf 
                    WHERE user_id = %s AND personal_rating IS NOT NULL
                    """,
                    (user_id,)
                )
                
                avg_rating = cur.fetchone()[0]
                
                return {
                    "success": True,
                    "stats": {
                        "total_books": total_books,
                        "status_counts": status_counts,
                        "average_rating": float(avg_rating) if avg_rating else None
                    }
                }
                
        except Exception as e:
            print(f"❌ Error getting bookshelf stats: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

# Dependency to inject the BookshelfService
def get_bookshelf_service():
    """
    Dependency for injecting the BookshelfService.
    """
    return BookshelfService()
