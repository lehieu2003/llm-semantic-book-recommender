import os
import psycopg
import traceback
import os
import psycopg
import traceback
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

def get_db_connection():
    """Create and return a database connection."""
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        return conn
    except psycopg.OperationalError as e:
        print(f"❌ Database connection error: {e}")
        raise

def create_favorites_table():
    """Create favorites table for user's favorite books."""
    command = """
        CREATE TABLE IF NOT EXISTS favorites (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            isbn13 VARCHAR(13) NOT NULL,
            notes TEXT,
            favorite_reason VARCHAR(500),
            tags TEXT[],
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (isbn13) REFERENCES books(isbn13) ON DELETE CASCADE,
            UNIQUE(user_id, isbn13)
        );
    """
    
    # Create indexes for better performance
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_favorites_user_id ON favorites(user_id);",
        "CREATE INDEX IF NOT EXISTS idx_favorites_isbn13 ON favorites(isbn13);",
        "CREATE INDEX IF NOT EXISTS idx_favorites_created_at ON favorites(created_at);",
        "CREATE INDEX IF NOT EXISTS idx_favorites_tags ON favorites USING GIN(tags);"
    ]
    
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Create table
            cur.execute(command)
            
            # Create indexes
            for index in indexes:
                cur.execute(index)
                
        conn.commit()
        print("✅ Bảng 'favorites' và các index đã được tạo thành công.")
        
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Lỗi khi tạo bảng 'favorites': {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def add_book_to_favorites(user_id, isbn13, notes=None, favorite_reason=None, tags=None):
    """Add a book to user's favorites."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in books table
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (isbn13,))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in database"}
            
            # Check if already in favorites
            cur.execute("SELECT id FROM favorites WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if cur.fetchone():
                return {"success": False, "message": "Book already in favorites"}
            
            # Add to favorites
            insert_query = """
                INSERT INTO favorites (user_id, isbn13, notes, favorite_reason, tags)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """
            cur.execute(insert_query, (user_id, isbn13, notes, favorite_reason, tags))
            favorite_id = cur.fetchone()[0]
            
        conn.commit()
        return {"success": True, "message": "Book added to favorites", "favorite_id": str(favorite_id)}
        
    except Exception as e:
        print(f"❌ Error adding book to favorites: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to add book to favorites"}
    finally:
        if conn:
            conn.close()

def remove_book_from_favorites(user_id, isbn13):
    """Remove a book from user's favorites."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in user's favorites
            cur.execute("SELECT id FROM favorites WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in favorites"}
            
            # Remove from favorites
            cur.execute("DELETE FROM favorites WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            
        conn.commit()
        return {"success": True, "message": "Book removed from favorites"}
        
    except Exception as e:
        print(f"❌ Error removing book from favorites: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to remove book from favorites"}
    finally:
        if conn:
            conn.close()

def update_favorite_item(user_id, isbn13, notes=None, favorite_reason=None, tags=None):
    """Update a book's information in user's favorites."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in user's favorites
            cur.execute("SELECT id FROM favorites WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in favorites"}
            
            # Build update query dynamically
            update_fields = []
            update_values = []
            
            if notes is not None:
                update_fields.append("notes = %s")
                update_values.append(notes)
            if favorite_reason is not None:
                update_fields.append("favorite_reason = %s")
                update_values.append(favorite_reason)
            if tags is not None:
                update_fields.append("tags = %s")
                update_values.append(tags)
            
            if not update_fields:
                return {"success": False, "message": "No fields to update"}
            
            # Add updated_at timestamp
            update_fields.append("updated_at = CURRENT_TIMESTAMP")
            
            # Add user_id and isbn13 for WHERE clause
            update_values.extend([user_id, isbn13])
            
            update_query = f"""
                UPDATE favorites 
                SET {', '.join(update_fields)}
                WHERE user_id = %s AND isbn13 = %s
            """
            
            cur.execute(update_query, update_values)
            
        conn.commit()
        return {"success": True, "message": "Favorite item updated"}
        
    except Exception as e:
        print(f"❌ Error updating favorite item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update favorite item"}
    finally:
        if conn:
            conn.close()

def get_user_favorites(user_id, limit=50, offset=0, tags=None):
    """Get user's favorites with optional filtering by tags."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Build query with optional tags filter
            where_clause = "WHERE f.user_id = %s"
            query_params = [user_id]
            
            if tags:
                where_clause += " AND f.tags && %s"
                query_params.append(tags)
            
            query = f"""
                SELECT 
                    f.id, f.isbn13, f.notes, f.favorite_reason, f.tags,
                    f.created_at, f.updated_at,
                    b.title, b.authors, b.thumbnail, b.description, 
                    b.published_year, b.average_rating, b.num_pages
                FROM favorites f
                JOIN books b ON f.isbn13 = b.isbn13
                {where_clause}
                ORDER BY f.created_at DESC
                LIMIT %s OFFSET %s
            """
            
            query_params.extend([limit, offset])
            cur.execute(query, query_params)
            
            books = []
            for row in cur.fetchall():
                books.append({
                    'favorite_id': str(row[0]),
                    'isbn13': row[1],
                    'notes': row[2],
                    'favorite_reason': row[3],
                    'tags': row[4] if row[4] else [],
                    'created_at': row[5].isoformat() if row[5] else None,
                    'updated_at': row[6].isoformat() if row[6] else None,
                    'title': row[7],
                    'authors': row[8],
                    'thumbnail': row[9],
                    'description': row[10],
                    'published_year': row[11],
                    'average_rating': row[12],
                    'num_pages': row[13]
                })
            
            # Get total count
            count_where_clause = "WHERE user_id = %s"
            count_params = [user_id]
            if tags:
                count_where_clause += " AND tags && %s"
                count_params.append(tags)
                
            count_query = f"SELECT COUNT(*) FROM favorites {count_where_clause}"
            cur.execute(count_query, count_params)
            total_count = cur.fetchone()[0]
            
            return {
                "success": True,
                "books": books,
                "total_count": total_count,
                "limit": limit,
                "offset": offset
            }
        
    except Exception as e:
        print(f"❌ Error getting user favorites: {e}")
        return {"success": False, "message": "Failed to get favorites"}
    finally:
        if conn:
            conn.close()

def get_popular_favorite_tags(user_id=None, limit=20):
    """Get popular tags from favorites, optionally for a specific user."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if user_id:
                # Get tags for specific user
                query = """
                    SELECT unnest(tags) as tag, COUNT(*) as count
                    FROM favorites 
                    WHERE user_id = %s AND tags IS NOT NULL
                    GROUP BY tag
                    ORDER BY count DESC, tag
                    LIMIT %s
                """
                cur.execute(query, (user_id, limit))
            else:
                # Get all popular tags
                query = """
                    SELECT unnest(tags) as tag, COUNT(*) as count
                    FROM favorites 
                    WHERE tags IS NOT NULL
                    GROUP BY tag
                    ORDER BY count DESC, tag
                    LIMIT %s
                """
                cur.execute(query, (limit,))
            
            tags = []
            for row in cur.fetchall():
                tags.append({
                    'tag': row[0],
                    'count': row[1]
                })
            
            return {
                "success": True,
                "tags": tags
            }
        
    except Exception as e:
        print(f"❌ Error getting popular tags: {e}")
        return {"success": False, "message": "Failed to get popular tags"}
    finally:
        if conn:
            conn.close()

def get_favorites_stats(user_id):
    """Get user's favorites statistics."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get total count
            cur.execute("SELECT COUNT(*) FROM favorites WHERE user_id = %s", (user_id,))
            total_count = cur.fetchone()[0]
            
            # Get recent additions (last 30 days)
            cur.execute("""
                SELECT COUNT(*) FROM favorites 
                WHERE user_id = %s AND created_at >= NOW() - INTERVAL '30 days'
            """, (user_id,))
            recent_count = cur.fetchone()[0]
            
            return {
                "success": True,
                "stats": {
                    "total": total_count,
                    "recent": recent_count
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting favorites stats: {e}")
        return {"success": False, "message": "Failed to get favorites stats"}
    finally:
        if conn:
            conn.close()

def is_book_favorited(user_id, isbn13):
    """Check if a book is in user's favorites."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM favorites WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            return {"success": True, "is_favorited": cur.fetchone() is not None}
        
    except Exception as e:
        print(f"❌ Error checking if book is favorited: {e}")
        return {"success": False, "message": "Failed to check favorite status"}
    finally:
        if conn:
            conn.close()

# ==================== ADMIN FUNCTIONS ====================

def admin_get_all_favorites(page=1, limit=25, search='', user_filter=''):
    """Get all user favorites with pagination and filtering (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        offset = (page - 1) * limit
        
        # Build where clause
        where_conditions = []
        params = []
        
        if search:
            where_conditions.append("""
                (LOWER(b.title) LIKE LOWER(%s) 
                OR LOWER(b.authors) LIKE LOWER(%s) 
                OR LOWER(u.username) LIKE LOWER(%s))
            """)
            search_param = f"%{search}%"
            params.extend([search_param, search_param, search_param])
        
        if user_filter:
            where_conditions.append("LOWER(u.username) LIKE LOWER(%s)")
            params.append(f"%{user_filter}%")
        
        where_clause = "WHERE " + " AND ".join(where_conditions) if where_conditions else ""
        
        with conn.cursor() as cur:
            # Get total count
            count_query = f"""
                SELECT COUNT(*) 
                FROM favorites f
                JOIN users u ON f.user_id = u.user_id
                JOIN books b ON f.isbn13 = b.isbn13
                {where_clause}
            """
            cur.execute(count_query, params)
            total_count = cur.fetchone()[0]
            
            # Get favorite items
            query = f"""
                SELECT f.id, f.user_id, u.username, u.email, f.isbn13, 
                       b.title, b.authors, b.thumbnail, f.notes, f.favorite_reason,
                       f.tags, f.created_at, f.updated_at
                FROM favorites f
                JOIN users u ON f.user_id = u.user_id
                JOIN books b ON f.isbn13 = b.isbn13
                {where_clause}
                ORDER BY f.created_at DESC
                LIMIT %s OFFSET %s
            """
            cur.execute(query, params + [limit, offset])
            
            favorites = []
            for row in cur.fetchall():
                favorites.append({
                    'id': str(row[0]),
                    'user_id': str(row[1]),
                    'username': row[2],
                    'email': row[3],
                    'isbn13': row[4],
                    'title': row[5],
                    'authors': row[6],
                    'thumbnail': row[7],
                    'notes': row[8],
                    'favorite_reason': row[9],
                    'tags': row[10] or [],
                    'created_at': row[11].isoformat() if row[11] else None,
                    'updated_at': row[12].isoformat() if row[12] else None
                })
            
            total_pages = (total_count + limit - 1) // limit
            
            return {
                "success": True,
                "favorites": favorites,
                "pagination": {
                    "current_page": page,
                    "total_pages": total_pages,
                    "total_count": total_count,
                    "limit": limit
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting all favorites: {e}")
        traceback.print_exc()
        return {"success": False, "message": "Failed to get favorites"}
    finally:
        if conn:
            conn.close()

def admin_delete_favorite_item(favorite_id):
    """Delete a favorite item by ID (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Check if favorite item exists
            cur.execute("SELECT id FROM favorites WHERE id = %s", (favorite_id,))
            if not cur.fetchone():
                return {"success": False, "message": "Favorite item not found"}
            
            # Delete the favorite item
            cur.execute("DELETE FROM favorites WHERE id = %s", (favorite_id,))
            
        conn.commit()
        return {"success": True, "message": "Favorite item deleted successfully"}
        
    except Exception as e:
        print(f"❌ Error deleting favorite item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to delete favorite item"}
    finally:
        if conn:
            conn.close()

def admin_update_favorite_item(favorite_id, notes=None, favorite_reason=None, tags=None):
    """Update a favorite item by ID (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Check if favorite item exists
            cur.execute("SELECT id FROM favorites WHERE id = %s", (favorite_id,))
            if not cur.fetchone():
                return {"success": False, "message": "Favorite item not found"}
            
            # Build update query
            update_fields = []
            update_values = []
            
            if notes is not None:
                update_fields.append("notes = %s")
                update_values.append(notes)
            
            if favorite_reason is not None:
                update_fields.append("favorite_reason = %s")
                update_values.append(favorite_reason)
            
            if tags is not None:
                update_fields.append("tags = %s")
                update_values.append(tags)
            
            if not update_fields:
                return {"success": False, "message": "No fields to update"}
            
            update_fields.append("updated_at = CURRENT_TIMESTAMP")
            update_values.append(favorite_id)
            
            query = f"""
                UPDATE favorites 
                SET {', '.join(update_fields)}
                WHERE id = %s
            """
            
            cur.execute(query, update_values)
            
        conn.commit()
        return {"success": True, "message": "Favorite item updated successfully"}
        
    except Exception as e:
        print(f"❌ Error updating favorite item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update favorite item"}
    finally:
        if conn:
            conn.close()

def admin_get_user_favorites_stats():
    """Get favorites statistics for all users (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Get total favorite items
            cur.execute("SELECT COUNT(*) FROM favorites")
            total_items = cur.fetchone()[0]
            
            # Get most popular tags
            cur.execute("""
                SELECT UNNEST(tags) as tag, COUNT(*) as count
                FROM favorites 
                WHERE tags IS NOT NULL 
                GROUP BY tag 
                ORDER BY count DESC 
                LIMIT 10
            """)
            popular_tags = []
            for row in cur.fetchall():
                popular_tags.append({
                    'tag': row[0],
                    'count': row[1]
                })
            
            # Get users with most favorites
            cur.execute("""
                SELECT u.username, u.email, COUNT(f.id) as favorite_count
                FROM users u
                LEFT JOIN favorites f ON u.user_id = f.user_id
                GROUP BY u.user_id, u.username, u.email
                HAVING COUNT(f.id) > 0
                ORDER BY favorite_count DESC
                LIMIT 10
            """)
            top_users = []
            for row in cur.fetchall():
                top_users.append({
                    'username': row[0],
                    'email': row[1],
                    'favorite_count': row[2]
                })
            
            return {
                "success": True,
                "stats": {
                    "total_items": total_items,
                    "popular_tags": popular_tags,
                    "top_users": top_users
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting favorites stats: {e}")
        return {"success": False, "message": "Failed to get favorites stats"}
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🚀 Creating favorites table...")
    create_favorites_table()
    print("✅ Favorites setup completed!")