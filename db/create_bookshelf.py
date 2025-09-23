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

def create_bookshelf_table():
    """Create bookshelf table for user's personal book collection."""
    command = """
        CREATE TABLE IF NOT EXISTS bookshelf (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            isbn13 VARCHAR(13) NOT NULL,
            status VARCHAR(20) DEFAULT 'want_to_read' CHECK (status IN ('want_to_read', 'currently_reading', 'read')),
            progress INTEGER DEFAULT 0,
            notes TEXT,
            personal_rating REAL,
            date_started TIMESTAMP WITH TIME ZONE,
            date_finished TIMESTAMP WITH TIME ZONE,
            added_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (isbn13) REFERENCES books(isbn13) ON DELETE CASCADE,
            UNIQUE(user_id, isbn13)
        );
    """
    
    # Create indexes for better performance
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_bookshelf_user_id ON bookshelf(user_id);",
        "CREATE INDEX IF NOT EXISTS idx_bookshelf_isbn13 ON bookshelf(isbn13);",
        "CREATE INDEX IF NOT EXISTS idx_bookshelf_status ON bookshelf(status);",
        "CREATE INDEX IF NOT EXISTS idx_bookshelf_added_at ON bookshelf(added_at);"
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
        print("✅ Bảng 'bookshelf' và các index đã được tạo thành công.")
        
    except (Exception, psycopg.DatabaseError) as error:
        print(f"❌ Lỗi khi tạo bảng 'bookshelf': {error}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def add_book_to_bookshelf(user_id, isbn13, status='want_to_read', notes=None, personal_rating=None):
    """Add a book to user's bookshelf."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in books table
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (isbn13,))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in database"}
            
            # Check if already in bookshelf
            cur.execute("SELECT id FROM bookshelf WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if cur.fetchone():
                return {"success": False, "message": "Book already in bookshelf"}
            
            # Add to bookshelf
            insert_query = """
                INSERT INTO bookshelf (user_id, isbn13, status, notes, personal_rating)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """
            cur.execute(insert_query, (user_id, isbn13, status, notes, personal_rating))
            bookshelf_id = cur.fetchone()[0]
            
        conn.commit()
        return {"success": True, "message": "Book added to bookshelf", "bookshelf_id": str(bookshelf_id)}
        
    except Exception as e:
        print(f"❌ Error adding book to bookshelf: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to add book to bookshelf"}
    finally:
        if conn:
            conn.close()

def remove_book_from_bookshelf(user_id, isbn13):
    """Remove a book from user's bookshelf."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in user's bookshelf
            cur.execute("SELECT id FROM bookshelf WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in bookshelf"}
            
            # Remove from bookshelf
            cur.execute("DELETE FROM bookshelf WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            
        conn.commit()
        return {"success": True, "message": "Book removed from bookshelf"}
        
    except Exception as e:
        print(f"❌ Error removing book from bookshelf: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to remove book from bookshelf"}
    finally:
        if conn:
            conn.close()

def update_bookshelf_item(user_id, isbn13, status=None, progress=None, notes=None, personal_rating=None, date_started=None, date_finished=None):
    """Update a book's status in user's bookshelf."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Check if book exists in user's bookshelf
            cur.execute("SELECT id FROM bookshelf WHERE user_id = %s AND isbn13 = %s", (user_id, isbn13))
            if not cur.fetchone():
                return {"success": False, "message": "Book not found in bookshelf"}
            
            # Build update query dynamically
            update_fields = []
            update_values = []
            
            if status is not None:
                update_fields.append("status = %s")
                update_values.append(status)
            if progress is not None:
                update_fields.append("progress = %s")
                update_values.append(progress)
            if notes is not None:
                update_fields.append("notes = %s")
                update_values.append(notes)
            if personal_rating is not None:
                update_fields.append("personal_rating = %s")
                update_values.append(personal_rating)
            if date_started is not None:
                update_fields.append("date_started = %s")
                update_values.append(date_started)
            if date_finished is not None:
                update_fields.append("date_finished = %s")
                update_values.append(date_finished)
            
            if not update_fields:
                return {"success": False, "message": "No fields to update"}
            
            # Add updated_at timestamp
            update_fields.append("updated_at = CURRENT_TIMESTAMP")
            
            # Add user_id and isbn13 for WHERE clause
            update_values.extend([user_id, isbn13])
            
            update_query = f"""
                UPDATE bookshelf 
                SET {', '.join(update_fields)}
                WHERE user_id = %s AND isbn13 = %s
            """
            
            cur.execute(update_query, update_values)
            
        conn.commit()
        return {"success": True, "message": "Bookshelf item updated"}
        
    except Exception as e:
        print(f"❌ Error updating bookshelf item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update bookshelf item"}
    finally:
        if conn:
            conn.close()

def get_user_bookshelf(user_id, status=None, limit=50, offset=0):
    """Get user's bookshelf with optional filtering by status."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Build query with optional status filter
            where_clause = "WHERE bs.user_id = %s"
            query_params = [user_id]
            
            if status:
                where_clause += " AND bs.status = %s"
                query_params.append(status)
            
            query = f"""
                SELECT 
                    bs.id, bs.isbn13, bs.status, bs.progress, bs.notes, 
                    bs.personal_rating, bs.date_started, bs.date_finished, 
                    bs.added_at, bs.updated_at,
                    b.title, b.authors, b.thumbnail, b.description, 
                    b.published_year, b.average_rating, b.num_pages
                FROM bookshelf bs
                JOIN books b ON bs.isbn13 = b.isbn13
                {where_clause}
                ORDER BY bs.added_at DESC
                LIMIT %s OFFSET %s
            """
            
            query_params.extend([limit, offset])
            cur.execute(query, query_params)
            
            books = []
            for row in cur.fetchall():
                books.append({
                    'bookshelf_id': str(row[0]),
                    'isbn13': row[1],
                    'status': row[2],
                    'progress': row[3],
                    'notes': row[4],
                    'personal_rating': row[5],
                    'date_started': row[6].isoformat() if row[6] else None,
                    'date_finished': row[7].isoformat() if row[7] else None,
                    'added_at': row[8].isoformat() if row[8] else None,
                    'updated_at': row[9].isoformat() if row[9] else None,
                    'title': row[10],
                    'authors': row[11],
                    'thumbnail': row[12],
                    'description': row[13],
                    'published_year': row[14],
                    'average_rating': row[15],
                    'num_pages': row[16]
                })
            
            # Get total count
            count_where_clause = "WHERE user_id = %s"
            count_params = [user_id]
            if status:
                count_where_clause += " AND status = %s"
                count_params.append(status)
                
            count_query = f"SELECT COUNT(*) FROM bookshelf {count_where_clause}"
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
        print(f"❌ Error getting user bookshelf: {e}")
        return {"success": False, "message": "Failed to get bookshelf"}
    finally:
        if conn:
            conn.close()

def get_bookshelf_stats(user_id):
    """Get user's bookshelf statistics including average rating."""
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            # Get status counts
            status_query = """
                SELECT 
                    status,
                    COUNT(*) as count
                FROM bookshelf 
                WHERE user_id = %s 
                GROUP BY status
            """
            cur.execute(status_query, (user_id,))
            
            stats = {}
            total = 0
            for row in cur.fetchall():
                stats[row[0]] = row[1]
                total += row[1]
            
            # Get average personal rating (only for rated books)
            rating_query = """
                SELECT AVG(personal_rating)
                FROM bookshelf 
                WHERE user_id = %s AND personal_rating IS NOT NULL
            """
            cur.execute(rating_query, (user_id,))
            avg_rating_result = cur.fetchone()
            average_rating = float(avg_rating_result[0]) if avg_rating_result and avg_rating_result[0] else 0.0
            
            return {
                "success": True,
                "stats": {
                    "want_to_read": stats.get("want_to_read", 0),
                    "currently_reading": stats.get("currently_reading", 0),
                    "read": stats.get("read", 0),
                    "read_books": stats.get("read", 0),  # Alias for read count
                    "total": total,
                    "total_books": total,  # Alias for total count
                    "average_rating": round(average_rating, 1)
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting bookshelf stats: {e}")
        return {"success": False, "message": "Failed to get bookshelf stats"}
    finally:
        if conn:
            conn.close()

# ==================== ADMIN FUNCTIONS ====================

def admin_get_all_bookshelves(page=1, limit=25, search='', user_filter=''):
    """Get all user bookshelves with pagination and filtering (admin only)."""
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
                FROM bookshelf bs
                JOIN users u ON bs.user_id = u.user_id
                JOIN books b ON bs.isbn13 = b.isbn13
                {where_clause}
            """
            cur.execute(count_query, params)
            total_count = cur.fetchone()[0]
            
            # Get bookshelf items
            query = f"""
                SELECT bs.id, bs.user_id, u.username, u.email, bs.isbn13, 
                       b.title, b.authors, b.thumbnail, bs.status, bs.progress,
                       bs.notes, bs.personal_rating, bs.date_started, bs.date_finished,
                       bs.added_at, bs.updated_at
                FROM bookshelf bs
                JOIN users u ON bs.user_id = u.user_id
                JOIN books b ON bs.isbn13 = b.isbn13
                {where_clause}
                ORDER BY bs.added_at DESC
                LIMIT %s OFFSET %s
            """
            cur.execute(query, params + [limit, offset])
            
            bookshelves = []
            for row in cur.fetchall():
                bookshelves.append({
                    'id': str(row[0]),
                    'user_id': str(row[1]),
                    'username': row[2],
                    'email': row[3],
                    'isbn13': row[4],
                    'title': row[5],
                    'authors': row[6],
                    'thumbnail': row[7],
                    'status': row[8],
                    'progress': row[9],
                    'notes': row[10],
                    'personal_rating': row[11],
                    'date_started': row[12].isoformat() if row[12] else None,
                    'date_finished': row[13].isoformat() if row[13] else None,
                    'added_at': row[14].isoformat() if row[14] else None,
                    'updated_at': row[15].isoformat() if row[15] else None
                })
            
            total_pages = (total_count + limit - 1) // limit
            
            return {
                "success": True,
                "bookshelves": bookshelves,
                "pagination": {
                    "current_page": page,
                    "total_pages": total_pages,
                    "total_count": total_count,
                    "limit": limit
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting all bookshelves: {e}")
        traceback.print_exc()
        return {"success": False, "message": "Failed to get bookshelves"}
    finally:
        if conn:
            conn.close()

def admin_delete_bookshelf_item(bookshelf_id):
    """Delete a bookshelf item by ID (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Check if bookshelf item exists
            cur.execute("SELECT id FROM bookshelf WHERE id = %s", (bookshelf_id,))
            if not cur.fetchone():
                return {"success": False, "message": "Bookshelf item not found"}
            
            # Delete the bookshelf item
            cur.execute("DELETE FROM bookshelf WHERE id = %s", (bookshelf_id,))
            
        conn.commit()
        return {"success": True, "message": "Bookshelf item deleted successfully"}
        
    except Exception as e:
        print(f"❌ Error deleting bookshelf item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to delete bookshelf item"}
    finally:
        if conn:
            conn.close()

def admin_update_bookshelf_item(bookshelf_id, status=None, progress=None, notes=None, personal_rating=None):
    """Update a bookshelf item by ID (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Check if bookshelf item exists
            cur.execute("SELECT id FROM bookshelf WHERE id = %s", (bookshelf_id,))
            if not cur.fetchone():
                return {"success": False, "message": "Bookshelf item not found"}
            
            # Build update query
            update_fields = []
            update_values = []
            
            if status is not None:
                update_fields.append("status = %s")
                update_values.append(status)
            
            if progress is not None:
                update_fields.append("progress = %s")
                update_values.append(progress)
            
            if notes is not None:
                update_fields.append("notes = %s")
                update_values.append(notes)
            
            if personal_rating is not None:
                update_fields.append("personal_rating = %s")
                update_values.append(personal_rating)
            
            if not update_fields:
                return {"success": False, "message": "No fields to update"}
            
            update_fields.append("updated_at = CURRENT_TIMESTAMP")
            update_values.append(bookshelf_id)
            
            query = f"""
                UPDATE bookshelf 
                SET {', '.join(update_fields)}
                WHERE id = %s
            """
            
            cur.execute(query, update_values)
            
        conn.commit()
        return {"success": True, "message": "Bookshelf item updated successfully"}
        
    except Exception as e:
        print(f"❌ Error updating bookshelf item: {e}")
        if conn:
            conn.rollback()
        return {"success": False, "message": "Failed to update bookshelf item"}
    finally:
        if conn:
            conn.close()

def admin_get_user_bookshelf_stats():
    """Get bookshelf statistics for all users (admin only)."""
    conn = None
    try:
        conn = get_db_connection()
        
        with conn.cursor() as cur:
            # Get total bookshelf items
            cur.execute("SELECT COUNT(*) FROM bookshelf")
            total_items = cur.fetchone()[0]
            
            # Get status distribution
            cur.execute("""
                SELECT status, COUNT(*) 
                FROM bookshelf 
                GROUP BY status
            """)
            status_stats = dict(cur.fetchall())
            
            # Get users with most books
            cur.execute("""
                SELECT u.username, u.email, COUNT(bs.id) as book_count
                FROM users u
                LEFT JOIN bookshelf bs ON u.user_id = bs.user_id
                GROUP BY u.user_id, u.username, u.email
                HAVING COUNT(bs.id) > 0
                ORDER BY book_count DESC
                LIMIT 10
            """)
            top_users = []
            for row in cur.fetchall():
                top_users.append({
                    'username': row[0],
                    'email': row[1],
                    'book_count': row[2]
                })
            
            return {
                "success": True,
                "stats": {
                    "total_items": total_items,
                    "status_distribution": status_stats,
                    "top_users": top_users
                }
            }
        
    except Exception as e:
        print(f"❌ Error getting bookshelf stats: {e}")
        return {"success": False, "message": "Failed to get bookshelf stats"}
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    print("🚀 Creating bookshelf table...")
    create_bookshelf_table()
    print("✅ Bookshelf setup completed!")