from flask import Blueprint, jsonify, request, current_app
from utils.auth_utils import require_admin
from utils.db_utils import get_db_conn
import math
import traceback

book_info_bp = Blueprint('book_info_api', __name__, url_prefix='/api')

def get_api_db_conn():
    """Get database connection for API functions."""
    try:
        import psycopg
        import os
        from dotenv import load_dotenv
        
        load_dotenv()
        
        DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
        DB_NAME = os.getenv("DB_NAME", "postgres")
        DB_USER = os.getenv("DB_USER", "postgres")
        DB_PASS = os.getenv("DB_PASS")
        DB_PORT = os.getenv("DB_PORT", "5432")
        
        return psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
    except Exception as e:
        current_app.logger.error(f"Error connecting to DB: {e}")
        return None

def api_explore_trending():
    """Get trending books for explore page."""
    try:
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        sort_by = request.args.get('sort', 'rating')
        
        offset = (page - 1) * limit
        
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                sort_clause = ""
                if sort_by == 'rating':
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                elif sort_by == 'popularity':
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                elif sort_by == 'newest':
                    sort_clause = "ORDER BY published_year DESC"
                else:
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                
                cur.execute("""
                    SELECT COUNT(*) FROM books 
                    WHERE average_rating IS NOT NULL 
                    AND ratings_count IS NOT NULL 
                    AND ratings_count > 0
                """)
                total_books = cur.fetchone()[0]
                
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
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8],
                        'categories': book[9],
                        'simple_categories': book[10]
                    })
                
                total_pages = math.ceil(total_books / limit)
                
                pagination = {
                    'current_page': page,
                    'total_pages': total_pages,
                    'total_books': total_books,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                }
                
                return jsonify({
                    'success': True,
                    'books': books,
                    'pagination': pagination
                })
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting trending books: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Failed to get trending books'}), 500

def api_get_categories():
    """Get all available categories."""
    try:
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT simple_categories, COUNT(*) as book_count
                    FROM books 
                    WHERE simple_categories IS NOT NULL 
                    AND simple_categories != ''
                    GROUP BY simple_categories
                    ORDER BY book_count DESC
                """)
                
                categories_data = cur.fetchall()
                categories = []
                
                category_mapping = {
                    'Fiction': {'slug': 'van-hoc', 'name': 'Văn học', 'icon': '📖'},
                    'Science': {'slug': 'khoa-hoc-vien-tuong', 'name': 'Khoa học - Viễn tưởng', 'icon': '🔬'},
                    'History': {'slug': 'lich-su', 'name': 'Lịch sử', 'icon': '📜'},
                    'Business': {'slug': 'kinh-doanh', 'name': 'Kinh doanh', 'icon': '💼'},
                    'Psychology': {'slug': 'tam-ly', 'name': 'Tâm lý', 'icon': '🧠'},
                    'Mystery': {'slug': 'trinh-tham', 'name': 'Trinh thám', 'icon': '🔍'},
                    'Sports': {'slug': 'the-thao', 'name': 'Thể thao', 'icon': '⚽'},
                    'Travel': {'slug': 'du-lich', 'name': 'Du lịch', 'icon': '✈️'},
                    'Cooking': {'slug': 'nau-an', 'name': 'Nấu ăn', 'icon': '🍳'},
                    'Education': {'slug': 'giao-duc', 'name': 'Giáo dục', 'icon': '🎓'},
                    'Technology': {'slug': 'cong-nghe', 'name': 'Công nghệ', 'icon': '💻'},
                    'Health': {'slug': 'suc-khoe', 'name': 'Sức khỏe', 'icon': '❤️'},
                    'Family': {'slug': 'gia-dinh', 'name': 'Gia đình', 'icon': '👨‍👩‍👧‍👦'},
                    'Children': {'slug': 'thieu-nhi', 'name': 'Thiếu nhi', 'icon': '🧸'}
                }
                
                for cat_data in categories_data:
                    category_name = cat_data[0]
                    book_count = cat_data[1]
                    
                    if category_name in category_mapping:
                        cat_info = category_mapping[category_name]
                        categories.append({
                            'slug': cat_info['slug'],
                            'name': cat_info['name'],
                            'icon': cat_info['icon'],
                            'book_count': book_count,
                            'original_name': category_name
                        })
                
                return jsonify({
                    'success': True,
                    'categories': categories
                })
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting categories: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Failed to get categories'}), 500

def api_get_category_books(category_slug):
    """Get books by category."""
    try:
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 12, type=int)
        sort_by = request.args.get('sort', 'popularity')
        search = request.args.get('search', '')
        min_rating = request.args.get('min_rating', type=float)
        
        offset = (page - 1) * limit
        
        category_mapping = {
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
        
        db_category = category_mapping.get(category_slug)
        if not db_category:
            return jsonify({'success': False, 'error': 'Category not found'}), 404
        
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                where_conditions = ["simple_categories = %s"]
                params = [db_category]
                
                if search:
                    where_conditions.append("(LOWER(title) LIKE LOWER(%s) OR LOWER(authors) LIKE LOWER(%s))")
                    params.extend([f'%{search}%', f'%{search}%'])
                
                if min_rating:
                    where_conditions.append("average_rating >= %s")
                    params.append(min_rating)
                
                where_clause = " AND ".join(where_conditions)
                
                sort_clause = ""
                if sort_by == 'popularity':
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                elif sort_by == 'rating':
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                elif sort_by == 'newest':
                    sort_clause = "ORDER BY published_year DESC"
                elif sort_by == 'title':
                    sort_clause = "ORDER BY title ASC"
                else:
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                
                cur.execute(f"""
                    SELECT COUNT(*) FROM books 
                    WHERE {where_clause}
                """, params)
                total_books = cur.fetchone()[0]
                
                cur.execute(f"""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE {where_clause}
                    {sort_clause}
                    LIMIT %s OFFSET %s
                """, params + [limit, offset])
                
                books_data = cur.fetchall()
                books = []
                
                for i, book in enumerate(books_data):
                    books.append({
                        'id': book[0],
                        'isbn13': book[0],
                        'title': book[1],
                        'author': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                total_pages = math.ceil(total_books / limit)
                
                return jsonify({
                    'success': True,
                    'books': books,
                    'total_books': total_books,
                    'current_page': page,
                    'total_pages': total_pages,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                })
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting category books: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Failed to get category books'}), 500

def api_get_bestsellers(limit=10):
    """Get bestseller books."""
    try:
        page = request.args.get('page', 1, type=int)
        api_limit = request.args.get('limit', limit, type=int)
        period = request.args.get('period', 'all')
        sort_by = request.args.get('sort', 'popularity')
        search = request.args.get('search', '')
        category = request.args.get('category', '')
        
        offset = (page - 1) * api_limit
        
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor() as cur:
                where_conditions = ["ratings_count IS NOT NULL", "ratings_count > 10"]
                params = []
                
                if search:
                    where_conditions.append("(LOWER(title) LIKE LOWER(%s) OR LOWER(authors) LIKE LOWER(%s))")
                    params.extend([f'%{search}%', f'%{search}%'])
                
                if category:
                    category_mapping = {
                        'van-hoc': 'Fiction',
                        'kinh-te': 'Business',
                        'tam-ly': 'Psychology',
                        'khoa-hoc-vien-tuong': 'Science',
                        'lich-su': 'History',
                        'trinh-tham': 'Mystery'
                    }
                    db_category = category_mapping.get(category)
                    if db_category:
                        where_conditions.append("simple_categories = %s")
                        params.append(db_category)
                
                where_clause = " AND ".join(where_conditions)
                
                sort_clause = ""
                if sort_by == 'popularity':
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                elif sort_by == 'rating':
                    sort_clause = "ORDER BY average_rating DESC, ratings_count DESC"
                elif sort_by == 'views':
                    sort_clause = "ORDER BY ratings_count DESC"
                elif sort_by == 'recent':
                    sort_clause = "ORDER BY published_year DESC, ratings_count DESC"
                else:
                    sort_clause = "ORDER BY ratings_count DESC, average_rating DESC"
                
                cur.execute(f"""
                    SELECT COUNT(*) FROM books 
                    WHERE {where_clause}
                """, params)
                total_books = cur.fetchone()[0]
                
                cur.execute(f"""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year,
                           simple_categories
                    FROM books 
                    WHERE {where_clause}
                    {sort_clause}
                    LIMIT %s OFFSET %s
                """, params + [api_limit, offset])
                
                books_data = cur.fetchall()
                books = []
                
                for i, book in enumerate(books_data):
                    rank = offset + i + 1
                    books.append({
                        'id': book[0],
                        'isbn13': book[0],
                        'title': book[1],
                        'author': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8],
                        'category': book[9],
                        'rank': rank,
                        'views': book[6] or 0,
                        'sales': book[6] or 0
                    })
                
                total_pages = math.ceil(total_books / api_limit)
                
                return jsonify({
                    'success': True,
                    'books': books,
                    'total_books': total_books,
                    'current_page': page,
                    'total_pages': total_pages,
                    'has_next': page < total_pages,
                    'has_prev': page > 1
                })
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting bestsellers: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Failed to get bestsellers'}), 500

# Public API Endpoints
@book_info_bp.route('/explore/trending', methods=['GET'])
def explore_trending():
    """Get trending books for explore page."""
    return api_explore_trending()

@book_info_bp.route('/categories', methods=['GET'])
def get_categories():
    """Get all available categories."""
    return api_get_categories()

@book_info_bp.route('/categories/<category_slug>/books', methods=['GET'])
def get_category_books(category_slug):
    """Get books by category."""
    return api_get_category_books(category_slug)

@book_info_bp.route('/home/stats', methods=['GET'])
def home_stats():
    """Get homepage statistics."""
    return jsonify({'message': 'Homepage stats endpoint - Under construction'})

@book_info_bp.route('/home/new-releases', methods=['GET'])
def home_new_releases():
    """Get new releases for homepage."""
    try:
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': True, 'books': [], 'message': 'Database connection failed'})
        
        try:
            with conn.cursor() as cur:
                # Get books published in recent years (last 3 years)
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE published_year IS NOT NULL 
                    AND published_year >= EXTRACT(YEAR FROM CURRENT_DATE) - 3
                    AND average_rating IS NOT NULL
                    ORDER BY published_year DESC, average_rating DESC
                    LIMIT 10
                """)
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return jsonify({'success': True, 'books': books})
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting new releases: {e}")
        return jsonify({'success': True, 'books': []})

@book_info_bp.route('/home/bestsellers', methods=['GET'])
def home_bestsellers():
    """Get bestsellers for homepage."""
    return api_get_bestsellers(limit=10)

@book_info_bp.route('/home/top-rated', methods=['GET'])
def home_top_rated():
    """Get top-rated books for homepage."""
    try:
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': True, 'books': [], 'message': 'Database connection failed'})
        
        try:
            with conn.cursor() as cur:
                # Get books with highest ratings (minimum 10 ratings)
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE average_rating IS NOT NULL 
                    AND ratings_count IS NOT NULL 
                    AND ratings_count >= 10
                    ORDER BY average_rating DESC, ratings_count DESC
                    LIMIT 10
                """)
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return jsonify({'success': True, 'books': books})
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting top rated books: {e}")
        return jsonify({'success': True, 'books': []})

@book_info_bp.route('/home/personalized', methods=['GET'])
def home_personalized():
    """Get personalized recommendations for homepage."""
    try:
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': True, 'books': [], 'message': 'Database connection failed'})
        
        try:
            with conn.cursor() as cur:
                # For now, return popular books as placeholder for personalized recommendations
                # TODO: Implement actual personalized recommendation logic
                cur.execute("""
                    SELECT isbn13, title, authors, description, thumbnail, 
                           average_rating, ratings_count, num_pages, published_year
                    FROM books 
                    WHERE average_rating IS NOT NULL 
                    AND ratings_count IS NOT NULL 
                    AND ratings_count > 5
                    ORDER BY RANDOM()
                    LIMIT 10
                """)
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return jsonify({'success': True, 'books': books})
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error getting personalized recommendations: {e}")
        return jsonify({'success': True, 'books': []})

@book_info_bp.route('/search/quick', methods=['GET'])
def quick_search():
    """Quick search for books."""
    query = request.args.get('query', '')
    if not query:
        return jsonify({'success': False, 'error': 'Query parameter is required'}), 400
    
    try:
        conn = get_api_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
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
                    LIMIT 20
                """, (f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%'))
                
                books_data = cur.fetchall()
                books = []
                
                for book in books_data:
                    books.append({
                        'isbn13': book[0],
                        'title': book[1],
                        'authors': book[2],
                        'description': book[3] or 'Không có mô tả',
                        'image_url': book[4],
                        'average_rating': float(book[5]) if book[5] else 0.0,
                        'ratings_count': book[6] or 0,
                        'num_pages': book[7],
                        'published_year': book[8]
                    })
                
                return jsonify({'success': True, 'books': books, 'total_results': len(books)})
                
        finally:
            conn.close()
            
    except Exception as e:
        current_app.logger.error(f"Error in quick search: {e}")
        return jsonify({'success': False, 'error': 'Search failed'}), 500

# Admin-specific Book Management API Routes
@book_info_bp.route('/admin/books', methods=['GET'])
@require_admin
def admin_get_books(current_admin_user):
    """Get all books with pagination and search (admin only)."""
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 25, type=int)
    search = request.args.get('search', '').strip()
    offset = (page - 1) * limit
    
    conn = get_db_conn(current_app.config)
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor() as cur:
            where_clause = ""
            params = []
            if search:
                where_clause = "WHERE (LOWER(title) LIKE LOWER(%s) OR LOWER(authors) LIKE LOWER(%s) OR isbn13 LIKE %s)"
                search_param = f"%{search}%"
                params = [search_param, search_param, search_param]
            
            count_query = f"SELECT COUNT(*) FROM books {where_clause}"
            cur.execute(count_query, params)
            total_books = cur.fetchone()[0]
            
            books_query = f"""
                SELECT isbn13, title, authors, description, thumbnail
                FROM books {where_clause} ORDER BY title LIMIT %s OFFSET %s
            """
            cur.execute(books_query, params + [limit, offset])
            books_raw = cur.fetchall()
            
            books_data = [
                {'isbn13': b[0], 'title': b[1], 'authors': b[2], 'description': b[3], 'thumbnail': b[4]}
                for b in books_raw
            ]
            total_pages = (total_books + limit - 1) // limit
            
            return jsonify({
                'success': True, 'books': books_data,
                'pagination': {
                    'current_page': page, 'total_pages': total_pages,
                    'total_books': total_books, 'limit': limit
                }
            })
    except Exception as e:
        current_app.logger.error(f"Error in admin_get_books: {e}")
        return jsonify({'error': 'Failed to get books'}), 500
    finally:
        if conn:
            conn.close()

@book_info_bp.route('/admin/books', methods=['POST'])
@require_admin
def admin_add_book(current_admin_user):
    """Add a new book (admin only)."""
    data = request.get_json()
    required_fields = ['isbn13', 'title', 'authors']
    if not data or not all(field in data and data[field] for field in required_fields):
        return jsonify({'error': f'Missing required fields: {required_fields}'}), 400

    conn = get_db_conn(current_app.config)
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (data['isbn13'],))
            if cur.fetchone():
                return jsonify({'error': 'Book with this ISBN already exists'}), 409 # 409 Conflict
            
            # Define all possible fields for insertion
            fields = ['isbn13', 'isbn10', 'title', 'title_and_subtitle', 'authors', 
                      'categories', 'simple_categories', 'thumbnail', 'description', 
                      'tagged_description', 'published_year', 'average_rating', 
                      'num_pages', 'ratings_count', 'anger', 'disgust', 'fear', 'joy', 
                      'sadness', 'surprise', 'neutral']
            
            insert_columns = []
            insert_values_placeholders = []
            insert_values = []
            
            for field in fields:
                if field in data:
                    insert_columns.append(field)
                    insert_values_placeholders.append('%s')
                    insert_values.append(data[field])
            
            if not insert_columns: # Should not happen if required fields are present
                 return jsonify({'error': 'No data to insert'}), 400

            query = f"INSERT INTO books ({', '.join(insert_columns)}) VALUES ({', '.join(insert_values_placeholders)}) RETURNING isbn13"
            cur.execute(query, insert_values)
            new_isbn13 = cur.fetchone()[0]
            conn.commit()
            return jsonify({'success': True, 'message': 'Book added successfully', 'isbn13': new_isbn13}), 201
    except Exception as e:
        if conn: conn.rollback()
        current_app.logger.error(f"Error in admin_add_book: {e}")
        return jsonify({'error': 'Failed to add book'}), 500
    finally:
        if conn:
            conn.close()

@book_info_bp.route('/admin/books/<isbn13>', methods=['GET'])
@require_admin
def admin_get_book_detail(current_admin_user, isbn13):
    """Get detailed information about a specific book (admin only)."""
    conn = get_db_conn(current_app.config)
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT isbn13, isbn10, title, title_and_subtitle, authors, 
                       categories, simple_categories, thumbnail, description, 
                       tagged_description, published_year, average_rating, 
                       num_pages, ratings_count, anger, disgust, fear, joy, 
                       sadness, surprise, neutral, created_at, updated_at
                FROM books WHERE isbn13 = %s
            """, (isbn13,))
            book = cur.fetchone()
            if not book:
                return jsonify({'error': 'Book not found'}), 404
            
            book_data = {
                'isbn13': book[0], 'isbn10': book[1], 'title': book[2],
                'title_and_subtitle': book[3], 'authors': book[4],
                'categories': book[5], 'simple_categories': book[6],
                'thumbnail': book[7], 'description': book[8],
                'tagged_description': book[9], 'published_year': book[10],
                'average_rating': book[11], 'num_pages': book[12],
                'ratings_count': book[13], 'anger': book[14], 'disgust': book[15],
                'fear': book[16], 'joy': book[17], 'sadness': book[18],
                'surprise': book[19], 'neutral': book[20],
                'created_at': book[21].isoformat() if book[21] else None,
                'updated_at': book[22].isoformat() if book[22] else None
            }
            return jsonify({'success': True, 'book': book_data})
    except Exception as e:
        current_app.logger.error(f"Error in admin_get_book_detail: {e}")
        return jsonify({'error': 'Failed to get book details'}), 500
    finally:
        if conn:
            conn.close()

@book_info_bp.route('/admin/books/<isbn13>', methods=['PUT'])
@require_admin
def admin_edit_book(current_admin_user, isbn13):
    """Edit an existing book (admin only)."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    conn = get_db_conn(current_app.config)
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (isbn13,))
            if not cur.fetchone():
                return jsonify({'error': 'Book not found'}), 404
            
            update_fields = []
            update_values = []
            field_mapping = {
                'isbn10': 'isbn10', 'title': 'title', 'title_and_subtitle': 'title_and_subtitle',
                'authors': 'authors', 'categories': 'categories', 'simple_categories': 'simple_categories',
                'thumbnail': 'thumbnail', 'description': 'description', 'tagged_description': 'tagged_description',
                'published_year': 'published_year', 'average_rating': 'average_rating',
                'num_pages': 'num_pages', 'ratings_count': 'ratings_count', 'anger': 'anger',
                'disgust': 'disgust', 'fear': 'fear', 'joy': 'joy', 'sadness': 'sadness',
                'surprise': 'surprise', 'neutral': 'neutral'
            }
            for form_field, db_field in field_mapping.items():
                if form_field in data:
                    update_fields.append(f"{db_field} = %s")
                    update_values.append(data[form_field])
            
            if not update_fields:
                return jsonify({'success': True, 'message': 'No fields to update'}), 200 # Or 304 Not Modified
            
            update_fields.append("updated_at = CURRENT_TIMESTAMP")
            update_values.append(isbn13)
            
            query = f"UPDATE books SET {', '.join(update_fields)} WHERE isbn13 = %s"
            cur.execute(query, update_values)
            conn.commit()
            return jsonify({'success': True, 'message': 'Book updated successfully'})
    except Exception as e:
        if conn: conn.rollback()
        current_app.logger.error(f"Error in admin_edit_book: {e}")
        return jsonify({'error': 'Failed to update book'}), 500
    finally:
        if conn:
            conn.close()

@book_info_bp.route('/admin/books/<isbn13>', methods=['DELETE'])
@require_admin
def admin_delete_book(current_admin_user, isbn13):
    """Delete a book (admin only)."""
    conn = get_db_conn(current_app.config)
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT isbn13 FROM books WHERE isbn13 = %s", (isbn13,))
            if not cur.fetchone():
                return jsonify({'error': 'Book not found'}), 404
            
            # Add logic to check for related records (e.g., in bookshelf, favorites, embeddings)
            # and either prevent deletion or handle cascading deletes if appropriate.
            # For now, direct delete:
            cur.execute("DELETE FROM books WHERE isbn13 = %s", (isbn13,))
            conn.commit()
            
            # Consider deleting related embeddings as well
            # cur.execute("DELETE FROM book_embeddings_bert_base WHERE book_isbn13 = %s", (isbn13,))
            # conn.commit()

            return jsonify({'success': True, 'message': 'Book deleted successfully'})
    except Exception as e:
        if conn: conn.rollback()
        current_app.logger.error(f"Error in admin_delete_book: {e}")
        # Check for foreign key constraint violation (e.g., psycopg2.errors.ForeignKeyViolation)
        # if isinstance(e, psycopg2.errors.ForeignKeyViolation):
        #     return jsonify({'error': 'Cannot delete book. It is referenced in other records.'}), 409
        return jsonify({'error': 'Failed to delete book'}), 500
    finally:
        if conn:
            conn.close()
