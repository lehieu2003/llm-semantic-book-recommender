"""
Book service for handling book-related operations
"""
import os
import psycopg
from services.embedding_service import get_embedding

# DB config
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

def get_db_conn():
    """Get database connection."""
    try:
        return psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
    except Exception as e:
        print(f"❌ Error connecting to DB: {e}")
        return None

def exact_book_search(keyword: str, top_k=3):
    """Exact book search using BERT embeddings."""
    embedding = get_embedding(keyword)
    if not embedding:
        return []
    
    query = """
    SELECT 
        b.isbn13,
        b.title,
        b.authors,
        be.page_content,
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
        b.description,
        b.thumbnail
    FROM book_embeddings_bert_base be
    JOIN books b ON be.book_isbn13 = b.isbn13
    ORDER BY be.embedding <=> %(embedding)s::vector
    LIMIT %(limit)s
    """
    
    conn = get_db_conn()
    if not conn:
        return []
    
    try:
        with conn.cursor() as cur:
            cur.execute(query, {
                'embedding': embedding,
                'limit': top_k
            })
            results = cur.fetchall()
            
            books = []
            for result in results:
                books.append({
                    'isbn13': result[0],
                    'title': result[1],
                    'authors': result[2],
                    'content': result[3],
                    'similarity': float(result[4]),
                    'description': result[5],
                    'thumbnail': result[6]
                })
            
            return books
    except Exception as e:
        print(f"❌ Error in exact_book_search: {e}")
        return []
    finally:
        if conn:
            conn.close()

def thematic_search(keywords: list, top_k=3):
    """Thematic search using BERT embeddings."""
    if not keywords:
        return []
    
    # Combine keywords into a single query
    query_text = " ".join(keywords)
    embedding = get_embedding(query_text)
    if not embedding:
        return []
    
    query = """
    SELECT 
        b.isbn13,
        b.title,
        b.authors,
        be.page_content,
        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
        b.description,
        b.thumbnail
    FROM book_embeddings_bert_base be
    JOIN books b ON be.book_isbn13 = b.isbn13
    ORDER BY be.embedding <=> %(embedding)s::vector
    LIMIT %(limit)s
    """
    
    conn = get_db_conn()
    if not conn:
        return []
    
    try:
        with conn.cursor() as cur:
            cur.execute(query, {
                'embedding': embedding,
                'limit': top_k
            })
            results = cur.fetchall()
            
            books = []
            for result in results:
                books.append({
                    'isbn13': result[0],
                    'title': result[1],
                    'authors': result[2],
                    'content': result[3],
                    'similarity': float(result[4]),
                    'description': result[5],
                    'thumbnail': result[6]
                })
            
            return books
    except Exception as e:
        print(f"❌ Error in thematic_search: {e}")
        return []
    finally:
        if conn:
            conn.close()

def search_books(query: str, search_type: str = 'semantic', limit: int = 5):
    """Search books based on query and search type."""
    if search_type == 'exact':
        return exact_book_search(query, limit)
    elif search_type == 'thematic':
        keywords = query.split()
        return thematic_search(keywords, limit)
    else:  # semantic search (default)
        return exact_book_search(query, limit)

def get_books_paginated(page: int = 1, limit: int = 25, search: str = ''):
    """Get books with pagination and optional search."""
    offset = (page - 1) * limit
    
    conn = get_db_conn()
    if not conn:
        return {'error': 'Database connection failed'}
    
    try:
        with conn.cursor() as cur:
            # Build search condition
            where_clause = ""
            params = []
            
            if search:
                where_clause = """
                WHERE (LOWER(title) LIKE LOWER(%s) 
                    OR LOWER(authors) LIKE LOWER(%s) 
                    OR isbn13 LIKE %s)
                """
                search_param = f"%{search}%"
                params = [search_param, search_param, search_param]
            
            # Get total count
            count_query = f"SELECT COUNT(*) FROM books {where_clause}"
            cur.execute(count_query, params)
            total_books = cur.fetchone()[0]
            
            # Get books with pagination
            books_query = f"""
            SELECT isbn13, title, authors, description, thumbnail, categories
            FROM books {where_clause}
            ORDER BY title
            LIMIT %s OFFSET %s
            """
            params.extend([limit, offset])
            cur.execute(books_query, params)
            books = cur.fetchall()
            
            books_list = []
            for book in books:
                books_list.append({
                    'isbn13': book[0],
                    'title': book[1],
                    'authors': book[2],
                    'description': book[3],
                    'thumbnail': book[4],
                    'categories': book[5]
                })
            
            return {
                'success': True,
                'books': books_list,
                'pagination': {
                    'current_page': page,
                    'total_pages': (total_books + limit - 1) // limit,
                    'total_books': total_books,
                    'has_next': page * limit < total_books,
                    'has_prev': page > 1
                }
            }
            
    except Exception as e:
        print(f"❌ Error getting books: {e}")
        return {'error': 'Failed to get books'}
    finally:
        if conn:
            conn.close()

def get_book_by_isbn(isbn13: str):
    """Get detailed information about a specific book."""
    conn = get_db_conn()
    if not conn:
        return {'error': 'Database connection failed'}
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT isbn13, isbn10, title, authors, description, 
                       thumbnail, categories, simple_categories
                FROM books 
                WHERE isbn13 = %s
            """, (isbn13,))
            book = cur.fetchone()
            
            if not book:
                return {'error': 'Book not found'}
            
            return {
                'success': True,
                'book': {
                    'isbn13': book[0],
                    'isbn10': book[1],
                    'title': book[2],
                    'authors': book[3],
                    'description': book[4],
                    'thumbnail': book[5],
                    'categories': book[6],
                    'simple_categories': book[7]
                }
            }
            
    except Exception as e:
        print(f"❌ Error getting book detail: {e}")
        return {'error': 'Failed to get book details'}
    finally:
        if conn:
            conn.close()

def add_new_book(book_data: dict):
    """Add a new book to the database."""
    conn = get_db_conn()
    if not conn:
        return {'error': 'Database connection failed'}
    
    try:
        with conn.cursor() as cur:
            # Check if book already exists
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (book_data['isbn13'],))
            if cur.fetchone():
                return {'error': 'Book with this ISBN already exists'}
            
            # Insert new book
            cur.execute("""
                INSERT INTO books (isbn13, isbn10, title, authors, description, thumbnail, categories, simple_categories)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                book_data['isbn13'],
                book_data.get('isbn10'),
                book_data['title'],
                book_data['authors'],
                book_data.get('description'),
                book_data.get('thumbnail'),
                book_data.get('categories'),
                book_data.get('simple_categories')
            ))
            
            conn.commit()
            
            return {
                'success': True,
                'message': 'Book added successfully'
            }
            
    except Exception as e:
        print(f"❌ Error adding book: {e}")
        if conn:
            conn.rollback()
        return {'error': 'Failed to add book'}
    finally:
        if conn:
            conn.close()

def delete_book_by_isbn(isbn13: str):
    """Delete a book from the database."""
    conn = get_db_conn()
    if not conn:
        return {'error': 'Database connection failed'}
    
    try:
        with conn.cursor() as cur:
            # Check if book exists
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (isbn13,))
            if not cur.fetchone():
                return {'error': 'Book not found'}
            
            # Delete related embeddings first
            cur.execute("DELETE FROM book_embeddings_bert_base WHERE book_isbn13 = %s", (isbn13,))
            
            # Delete the book
            cur.execute("DELETE FROM books WHERE isbn13 = %s", (isbn13,))
            
            conn.commit()
            
            return {
                'success': True,
                'message': 'Book deleted successfully'
            }
            
    except Exception as e:
        print(f"❌ Error deleting book: {e}")
        if conn:
            conn.rollback()
        return {'error': 'Failed to delete book'}
    finally:
        if conn:
            conn.close()

def get_admin_stats():
    """Get system statistics for admin dashboard."""
    conn = get_db_conn()
    if not conn:
        return {'error': 'Database connection failed'}
    
    try:
        with conn.cursor() as cur:
            # Get user count by role
            cur.execute("""
                SELECT role, COUNT(*) 
                FROM users 
                WHERE is_active = TRUE 
                GROUP BY role
            """)
            user_stats = dict(cur.fetchall())
            
            # Get total books
            cur.execute("SELECT COUNT(*) FROM books")
            total_books = cur.fetchone()[0]
            
            # Get total chat sessions
            cur.execute("SELECT COUNT(*) FROM chat_sessions_bert_base")
            total_sessions = cur.fetchone()[0]
            
            # Get total messages
            cur.execute("SELECT COUNT(*) FROM chat_messages_bert_base")
            total_messages = cur.fetchone()[0]
            
            # Get active users (logged in within last 7 days)
            cur.execute("""
                SELECT COUNT(*) 
                FROM users 
                WHERE last_login > NOW() - INTERVAL '7 days' AND is_active = TRUE
            """)
            active_users = cur.fetchone()[0]
            
        return {
            'success': True,
            'stats': {
                'users': {
                    'total': sum(user_stats.values()),
                    'admins': user_stats.get('admin', 0),
                    'regular_users': user_stats.get('user', 0),
                    'active_last_7_days': active_users
                },
                'books': {
                    'total': total_books
                },
                'chat': {
                    'total_sessions': total_sessions,
                    'total_messages': total_messages
                }
            }
        }
        
    except Exception as e:
        print(f"❌ Error getting admin stats: {e}")
        return {'error': 'Failed to get statistics'}
    finally:
        if conn:
            conn.close()

def get_book_recommendations(preferences: dict, limit: int = 5):
    """Get book recommendations based on user preferences."""
    # This is a placeholder implementation
    # You can enhance this based on your recommendation algorithm
    query = preferences.get('genres', '') + ' ' + preferences.get('topics', '')
    if query.strip():
        return search_books(query.strip(), 'semantic', limit)
    else:
        # Return popular books if no preferences
        return exact_book_search('popular books', limit)
