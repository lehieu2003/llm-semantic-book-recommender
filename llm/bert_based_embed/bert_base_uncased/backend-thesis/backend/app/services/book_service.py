import os
import psycopg
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from app.core.config import settings
from app.schemas.book import Book, BookSearchResult, BookDetailed, AdvancedSearchParams

# Import required modules
import psycopg
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class BookService:
    """
    Service for book-related operations.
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
    
    async def get_books(self, skip: int = 0, limit: int = 100) -> Dict[str, Any]:
        """
        Get all books with pagination.
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get total count for pagination
                cur.execute("SELECT COUNT(*) FROM books")
                total_count = cur.fetchone()[0]
                
                # Get books with pagination
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year,
                           categories, simple_categories
                    FROM books
                    ORDER BY title
                    LIMIT %s OFFSET %s
                """, (limit, skip))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        "isbn13": book[0],
                        "title": book[1],
                        "authors": book[2],
                        "description": book[3],
                        "thumbnail": book[4],
                        "average_rating": float(book[5]) if book[5] else 0.0,
                        "ratings_count": book[6] or 0,
                        "num_pages": book[7] or 0,
                        "published_year": book[8] or 0,
                        "categories": book[9],
                        "simple_categories": book[10]
                    })
                
                return {
                    "success": True,
                    "books": books,
                    "total": total_count,
                    "page": (skip // limit) + 1,
                    "total_pages": (total_count + limit - 1) // limit
                }
                
        except Exception as e:
            logger.error(f"❌ Error getting books: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def advanced_search_books(self, search_params: AdvancedSearchParams) -> Dict[str, Any]:
        """
        Advanced search for books with multiple filters and sorting options.
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Build the WHERE clause based on search parameters
                where_conditions = []
                params = []
                
                # Keyword search in title or title_and_subtitle
                if search_params.keyword and search_params.keyword.strip():
                    where_conditions.append("(title ILIKE %s OR title_and_subtitle ILIKE %s)")
                    keyword_param = f"%{search_params.keyword.strip()}%"
                    params.extend([keyword_param, keyword_param])
                
                # Author search
                if search_params.author and search_params.author.strip():
                    where_conditions.append("authors ILIKE %s")
                    params.append(f"%{search_params.author.strip()}%")
                
                # Category filter
                if search_params.category and search_params.category.strip():
                    where_conditions.append("(categories ILIKE %s OR simple_categories ILIKE %s)")
                    category_param = f"%{search_params.category.strip()}%"
                    params.extend([category_param, category_param])
                
                # Published year range
                if search_params.published_year_from is not None:
                    where_conditions.append("published_year >= %s")
                    params.append(search_params.published_year_from)
                
                if search_params.published_year_to is not None:
                    where_conditions.append("published_year <= %s")
                    params.append(search_params.published_year_to)
                
                # Rating range
                if search_params.rating_from is not None:
                    where_conditions.append("average_rating >= %s")
                    params.append(search_params.rating_from)
                
                if search_params.rating_to is not None:
                    where_conditions.append("average_rating <= %s")
                    params.append(search_params.rating_to)
                
                # Build WHERE clause
                where_clause = ""
                if where_conditions:
                    where_clause = "WHERE " + " AND ".join(where_conditions)
                
                # Build ORDER BY clause
                valid_order_fields = {
                    "title": "title",
                    "created_at": "created_at",
                    "updated_at": "updated_at",
                    "rating": "average_rating",
                    "published_year": "published_year"
                }
                
                order_field = valid_order_fields.get(search_params.order_by, "title")
                order_direction = "DESC" if search_params.order_direction.lower() == "desc" else "ASC"
                order_clause = f"ORDER BY {order_field} {order_direction} NULLS LAST"
                
                # Get total count for pagination
                count_query = f"SELECT COUNT(*) FROM books {where_clause}"
                cur.execute(count_query, params)
                total_count = cur.fetchone()[0]
                
                # Get books with pagination
                books_query = f"""
                    SELECT isbn13, isbn10, title, title_and_subtitle, authors, 
                           categories, simple_categories, thumbnail, description, 
                           tagged_description, published_year, average_rating, 
                           num_pages, ratings_count, created_at, updated_at
                    FROM books
                    {where_clause}
                    {order_clause}
                    LIMIT %s OFFSET %s
                """
                
                # Add pagination parameters
                pagination_params = params + [search_params.limit, search_params.skip]
                cur.execute(books_query, pagination_params)
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        "isbn13": book[0],
                        "isbn10": book[1],
                        "title": book[2],
                        "title_and_subtitle": book[3],
                        "authors": book[4],
                        "categories": book[5],
                        "simple_categories": book[6],
                        "thumbnail": book[7],
                        "description": book[8],
                        "tagged_description": book[9],
                        "published_year": book[10] or 0,
                        "average_rating": float(book[11]) if book[11] else 0.0,
                        "num_pages": book[12] or 0,
                        "ratings_count": book[13] or 0,
                        "created_at": book[14].isoformat() if book[14] else None,
                        "updated_at": book[15].isoformat() if book[15] else None
                    })
                
                return {
                    "success": True,
                    "books": books,
                    "total": total_count,
                    "page": (search_params.skip // search_params.limit) + 1,
                    "total_pages": (total_count + search_params.limit - 1) // search_params.limit,
                    "search_params": {
                        "keyword": search_params.keyword,
                        "author": search_params.author,
                        "category": search_params.category,
                        "published_year_from": search_params.published_year_from,
                        "published_year_to": search_params.published_year_to,
                        "rating_from": search_params.rating_from,
                        "rating_to": search_params.rating_to,
                        "order_by": search_params.order_by,
                        "order_direction": search_params.order_direction
                    }
                }
                
        except Exception as e:
            logger.error(f"❌ Error in advanced search: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_book(self, isbn13: str) -> Dict[str, Any]:
        """
        Get a specific book by ISBN13.
        """
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get book details
                cur.execute("""
                    SELECT isbn13, isbn10, title, title_and_subtitle, authors, 
                           categories, simple_categories, thumbnail, description, 
                           tagged_description, published_year, average_rating, 
                           num_pages, ratings_count,
                           anger, disgust, fear, joy, sadness, surprise, neutral
                    FROM books
                    WHERE isbn13 = %s
                """, (isbn13,))
                
                book_data = cur.fetchone()
                if not book_data:
                    return {"success": False, "error": "Book not found"}
                
                book = {
                    "isbn13": book_data[0],
                    "isbn10": book_data[1],
                    "title": book_data[2],
                    "title_and_subtitle": book_data[3],
                    "authors": book_data[4],
                    "categories": book_data[5],
                    "simple_categories": book_data[6],
                    "thumbnail": book_data[7],
                    "description": book_data[8],
                    "tagged_description": book_data[9],
                    "published_year": book_data[10] or 0,
                    "average_rating": float(book_data[11]) if book_data[11] else 0.0,
                    "num_pages": book_data[12] or 0,
                    "ratings_count": book_data[13] or 0,
                    "emotions": {
                        "anger": float(book_data[14]) if book_data[14] else 0.0,
                        "disgust": float(book_data[15]) if book_data[15] else 0.0,
                        "fear": float(book_data[16]) if book_data[16] else 0.0,
                        "joy": float(book_data[17]) if book_data[17] else 0.0,
                        "sadness": float(book_data[18]) if book_data[18] else 0.0,
                        "surprise": float(book_data[19]) if book_data[19] else 0.0,
                        "neutral": float(book_data[20]) if book_data[20] else 0.0
                    }
                }
                
                return {
                    "success": True,
                    "book": book
                }
                
        except Exception as e:
            logger.error(f"❌ Error getting book details: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_trending_books(self, page: int = 1, limit: int = 20, sort_by: str = 'rating'):
        """Get trending books for explore page."""
        # Calculate offset
        offset = (page - 1) * limit
        
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Build sort clause
                sort_clause = ""
                if sort_by == 'rating':
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                elif sort_by == 'popularity':
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                elif sort_by == 'newest':
                    sort_clause = "ORDER BY published_year DESC"
                else:
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                
                # Get total count for pagination
                cur.execute("""
                    SELECT COUNT(*) FROM books 
                    WHERE average_rating IS NOT NULL 
                    AND ratings_count IS NOT NULL 
                    AND ratings_count > 0
                """)
                total_books = cur.fetchone()[0]
                
                # Get trending books
                cur.execute(f"""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year,
                           categories, simple_categories
                    FROM books 
                    WHERE average_rating IS NOT NULL 
                    AND ratings_count IS NOT NULL 
                    AND ratings_count > 0
                    {sort_clause}
                    LIMIT %s OFFSET %s
                """, (limit, offset))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    # Ensure required fields are not None and handle optional fields safely
                    books.append(BookSearchResult(
                        isbn13=book[0],
                        title=book[1] or "", # Ensure title isn't None
                        authors=book[2] or "", # Handle None authors with empty string
                        description=book[3],
                        image_url=book[4],
                        average_rating=float(book[5]) if book[5] else 0.0,
                        ratings_count=book[6] or 0,
                        num_pages=book[7] or 0,
                        published_year=book[8] or 0,
                        categories=book[9],
                        simple_categories=book[10]
                    ))
                
                # Calculate pagination
                total_pages = (total_books + limit - 1) // limit
                
                pagination = {
                    'current_page': page,
                    'total_pages': total_pages,
                    'total_books': total_books,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                }
                
                return {
                    'success': True,
                    'books': books,
                    'pagination': pagination
                }
                
        except Exception as e:
            print(f"❌ Error getting trending books: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_categories(self):
        """Get all available categories."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get categories with book counts
                cur.execute("""
                    SELECT DISTINCT categories
                    FROM books
                    WHERE categories IS NOT NULL 
                    ORDER BY categories
                """)
                
                categories_data = cur.fetchall()
                categories = []
                for category in categories_data:
                    categories.append({
                        'name': category[0],
                    })

                
                return {
                    'success': True,
                    'categories': categories
                }
                
        except Exception as e:
            print(f"❌ Error getting categories: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_category_books(self, category_slug: str, page: int = 1, limit: int = 12):
        """Get books by category."""
        # Calculate offset
        offset = (page - 1) * limit
        
        # Slug to category mapping
        slug_to_category = {
            'van-hoc': 'Fiction',
            'khoa-hoc-vien-tuong': 'Science',
            'lich-su': 'History',
            'kinh-doanh': 'Business',
            'tam-ly': 'Psychology',
            'trinh-tham': 'Mystery',
            'the-thao': 'Sports',
            'du-lich': 'Travel',
            'nau-an': 'Cooking',
            'giao-duc': 'Education',
            'cong-nghe': 'Technology',
            'suc-khoe': 'Health',
            'gia-dinh': 'Family',
            'thieu-nhi': 'Children'
        }
        
        # Get category name from slug
        category_name = None
        for slug, name in slug_to_category.items():
            if slug == category_slug:
                category_name = name
                break
        
        if not category_name:
            return {"success": False, "error": "Category not found"}
        
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get total count for pagination
                cur.execute("""
                    SELECT COUNT(*) FROM books 
                    WHERE simple_categories = %s
                """, (category_name,))
                
                total_books = cur.fetchone()[0]
                
                # Get books by category
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year,
                           categories, simple_categories
                    FROM books 
                    WHERE simple_categories = %s
                    ORDER BY average_rating DESC NULLS LAST, ratings_count DESC NULLS LAST
                    LIMIT %s OFFSET %s
                """, (category_name, limit, offset))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append(BookSearchResult(
                        isbn13=book[0],
                        title=book[1],
                        authors=book[2],
                        description=book[3],
                        image_url=book[4],
                        average_rating=float(book[5]) if book[5] else 0.0,
                        ratings_count=book[6] or 0,
                        num_pages=book[7],
                        published_year=book[8],
                        categories=book[9],
                        simple_categories=book[10]
                    ))
                
                # Calculate pagination
                total_pages = (total_books + limit - 1) // limit
                
                pagination = {
                    'current_page': page,
                    'total_pages': total_pages,
                    'total_books': total_books,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                }
                
                return {
                    'success': True,
                    'books': books,
                    'pagination': pagination,
                    'category': {
                        'name': category_name,
                        'slug': category_slug
                    }
                }
                
        except Exception as e:
            print(f"❌ Error getting category books: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    # Admin Book Operations
    # These methods are used by the admin endpoints for book management
    
    async def get_all_books(self, limit: int = 20, offset: int = 0, search: Optional[str] = None) -> Dict[str, Any]:
        """
        Get all books with pagination and optional search.
        
        Args:
            limit: Maximum number of books to return
            offset: Number of books to skip
            search: Optional search term for filtering
            
        Returns:
            Dictionary with success status, books list, and count
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            books = []
            total_count = 0
            
            with conn.cursor() as cur:
                # Base query
                count_query = "SELECT COUNT(*) FROM books"
                query = """
                    SELECT 
                        isbn13, isbn10, title, authors, categories,
                        average_rating, ratings_count, description, thumbnail,
                        published_year, num_pages, title_and_subtitle, tagged_description,
                        simple_categories
                    FROM books
                """
                
                # Add search condition if provided
                params = []
                where_clause = ""
                if search and search.strip():  # Only apply search if it's not empty
                    where_clause = """
                        WHERE 
                            title ILIKE %s OR 
                            authors ILIKE %s OR 
                            isbn13 LIKE %s OR
                            isbn10 LIKE %s OR
                            categories ILIKE %s
                    """
                    search_param = f"%{search}%"
                    params = [search_param, search_param, search_param, search_param, search_param]
                    count_query += " " + where_clause
                
                # Get total count
                cur.execute(count_query, params if params else None)
                total_count = cur.fetchone()[0]
                
                # Get paginated books
                if where_clause:
                    query += " " + where_clause
                
                query += " ORDER BY title LIMIT %s OFFSET %s"
                params.append(limit)
                params.append(offset)
                
                cur.execute(query, params)
                
                for row in cur.fetchall():
                    books.append({
                        "isbn13": row[0],
                        "isbn10": row[1],
                        "title": row[2],
                        "authors": row[3],
                        "categories": row[4],
                        "average_rating": float(row[5]) if row[5] is not None else None,
                        "ratings_count": row[6],
                        "description": row[7],
                        "thumbnail": row[8],
                        "published_year": row[9],
                        "num_pages": row[10],
                        "title_and_subtitle": row[11],
                        "tagged_description": row[12],
                        "simple_categories": row[13]
                    })
            
            return {
                "success": True, 
                "books": books, 
                "total": total_count,
                "page": (offset // limit) + 1,
                "total_pages": (total_count + limit - 1) // limit  # Ceiling division
            }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to retrieve books: {str(e)}"}
        finally:
            if conn:
                conn.close()
    
    async def update_book(self, isbn13: str, update_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update book information.
        
        Args:
            isbn13: ISBN13 of the book to update
            update_data: Dictionary of fields to update
            
        Returns:
            Dictionary with success status and message
        """
        if not update_data:
            return {"success": False, "error": "No update data provided"}
        
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if book exists
                cur.execute("SELECT 1 FROM books WHERE isbn13 = %s", (isbn13,))
                if not cur.fetchone():
                    return {"success": False, "error": "Book not found"}
                
                # Build and execute the update query
                set_clauses = []
                params = []
                
                for key, value in update_data.items():
                    set_clauses.append(f"{key} = %s")
                    params.append(value)
                
                query = f"UPDATE books SET {', '.join(set_clauses)} WHERE isbn13 = %s"
                params.append(isbn13)
                
                cur.execute(query, params)
                conn.commit()
            
            return {"success": True, "message": "Book updated successfully"}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to update book: {str(e)}"}
        finally:
            if conn:
                conn.close()
    
    async def create_book(self, book_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add a new book.
        
        Args:
            book_data: Dictionary with book details
            
        Returns:
            Dictionary with success status and message
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if book already exists
                cur.execute("SELECT 1 FROM books WHERE isbn13 = %s", (book_data.get("isbn13"),))
                if cur.fetchone():
                    return {"success": False, "error": "Book with this ISBN13 already exists"}
                
                # Validate that mandatory fields are present
                required_fields = ["isbn13", "title"]
                for field in required_fields:
                    if field not in book_data or not book_data[field]:
                        return {"success": False, "error": f"Missing required field: {field}"}
                
                # Map input fields to database fields, checking for valid column names
                valid_columns = [
                    "isbn13", "isbn10", "title", "title_and_subtitle", "authors", 
                    "categories", "simple_categories", "thumbnail", "description", 
                    "tagged_description", "published_year", "average_rating", 
                    "num_pages", "ratings_count", "anger", "disgust", "fear", 
                    "joy", "sadness", "surprise", "neutral"
                ]
                
                # Extract valid fields from book_data
                fields = []
                placeholders = []
                values = []
                
                for key, value in book_data.items():
                    if key in valid_columns:
                        fields.append(key)
                        placeholders.append("%s")
                        values.append(value)
                
                # Build and execute the insert query
                query = f"INSERT INTO books ({', '.join(fields)}) VALUES ({', '.join(placeholders)})"
                
                cur.execute(query, values)
                conn.commit()
            
            return {"success": True, "message": "Book added successfully", "isbn13": book_data.get("isbn13")}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to add book: {str(e)}"}
        finally:
            if conn:
                conn.close()
    
    async def delete_book(self, isbn13: str) -> Dict[str, Any]:
        """
        Delete a book.
        
        Args:
            isbn13: ISBN13 of the book to delete
            
        Returns:
            Dictionary with success status and message
        """
        try:
            conn = self.get_db_conn()
            if not conn:
                return {"success": False, "error": "Database connection failed"}
            
            with conn.cursor() as cur:
                # Check if book exists
                cur.execute("SELECT 1 FROM books WHERE isbn13 = %s", (isbn13,))
                if not cur.fetchone():
                    return {"success": False, "error": "Book not found"}
                
                # Delete the book
                cur.execute("DELETE FROM books WHERE isbn13 = %s", (isbn13,))
                conn.commit()
            
            return {"success": True, "message": "Book deleted successfully"}
        
        except Exception as e:
            return {"success": False, "error": f"Failed to delete book: {str(e)}"}
        finally:
            if conn:
                conn.close()

    # Home Page Methods
    async def get_home_stats(self) -> Dict[str, Any]:
        """Get statistics for home page."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Get total books count
                cur.execute("SELECT COUNT(*) FROM books")
                total_books = cur.fetchone()[0]
                
                # Get average rating
                cur.execute("SELECT AVG(average_rating) FROM books WHERE average_rating IS NOT NULL")
                avg_rating = cur.fetchone()[0]
                
                # Get total ratings count
                cur.execute("SELECT SUM(ratings_count) FROM books WHERE ratings_count IS NOT NULL")
                total_ratings = cur.fetchone()[0]
                
                # Get total authors (approximate)
                cur.execute("SELECT COUNT(DISTINCT authors) FROM books WHERE authors IS NOT NULL")
                total_authors = cur.fetchone()[0]
                
                return {
                    "success": True,
                    "stats": {
                        "total_books": total_books or 0,
                        "average_rating": round(float(avg_rating), 2) if avg_rating else 0.0,
                        "total_ratings": total_ratings or 0,
                        "total_authors": total_authors or 0
                    }
                }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to get stats: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def get_new_releases(self, limit: int = 12) -> Dict[str, Any]:
        """Get new releases for home page."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE published_year IS NOT NULL
                    ORDER BY published_year DESC, average_rating DESC NULLS LAST
                    LIMIT %s
                """, (limit,))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3],
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return {
                    "success": True,
                    "books": books,
                    "total_results": len(books)
                }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to get new releases: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def get_top_rated(self, limit: int = 12) -> Dict[str, Any]:
        """Get top rated books for home page."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE average_rating IS NOT NULL AND ratings_count > 10
                    ORDER BY average_rating DESC, ratings_count DESC
                    LIMIT %s
                """, (limit,))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3],
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return {
                    "success": True,
                    "books": books,
                    "total_results": len(books)
                }
        
        except Exception as e:
            return {"success": False, "error": f"Failed to get top rated books: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def get_personalized_recommendations(self, user_id: Optional[str] = None, limit: int = 12) -> Dict[str, Any]:
        """Get personalized recommendations for home page."""
        # For now, return trending books as fallback (note)
        # In the future, this can be enhanced with user behavior analysis
        return await self.get_trending_books(page=1, limit=limit, sort_by="rating")

    async def quick_search(self, query: str, limit: int = 20) -> Dict[str, Any]:
        """Quick search for books by title, authors, or description."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Search in title, authors, and description
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE (LOWER(title) LIKE LOWER(%s) 
                           OR LOWER(authors) LIKE LOWER(%s) 
                           OR LOWER(description) LIKE LOWER(%s))
                    ORDER BY 
                        CASE WHEN LOWER(title) LIKE LOWER(%s) THEN 1 ELSE 2 END,
                        average_rating DESC NULLS LAST,
                        ratings_count DESC NULLS LAST
                    LIMIT %s
                """, (f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%', limit))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3],
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return {
                    "success": True,
                    "books": books,
                    "total_results": len(books)
                }
        
        except Exception as e:
            return {"success": False, "error": f"Search failed: {str(e)}"}
        finally:
            if conn:
                conn.close()


# Dependency to inject the BookService
def get_book_service():
    """
    Dependency for injecting the BookService.
    """
    return BookService()
