import os
import psycopg
import traceback
from dotenv import load_dotenv
from datetime import datetime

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
        print(f"Error connecting to database: {e}")
        traceback.print_exc()
        return None

def create_ratings_table():
    """Create the ratings table if it doesn't exist."""
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # Check the primary key column name in the users table
            cur.execute("""
                SELECT a.attname
                FROM   pg_index i
                JOIN   pg_attribute a ON a.attrelid = i.indrelid
                                     AND a.attnum = ANY(i.indkey)
                WHERE  i.indrelid = 'users'::regclass
                AND    i.indisprimary;
            """)
            result = cur.fetchone()
            
            if not result:
                print("❌ Could not determine primary key of users table")
                # Check if 'user_id' column exists in users table
                cur.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'users'
                """)
                columns = [row[0] for row in cur.fetchall()]
                print(f"Available columns in users table: {columns}")
                
                # Check if user_id exists
                if 'user_id' in columns:
                    user_id_column = 'user_id'
                elif 'id' in columns:
                    user_id_column = 'id'
                elif 'uid' in columns:
                    user_id_column = 'uid'
                else:
                    # Just use the first column as a guess
                    user_id_column = columns[0] if columns else 'id'
                print(f"⚠️ Using '{user_id_column}' as users primary key")
            else:
                user_id_column = result[0]
                print(f"ℹ️ Users table primary key column: {user_id_column}")
            
            # Create the table if it doesn't exist
            # Check if the table already exists
            cur.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'ratings')")
            table_exists = cur.fetchone()[0]
            
            if not table_exists:
                # Create the table with IF NOT EXISTS for extra safety
                cur.execute(f"""
                    CREATE TABLE IF NOT EXISTS ratings (
                        id SERIAL PRIMARY KEY,
                        user_id UUID NOT NULL REFERENCES users({user_id_column}) ON DELETE CASCADE,
                        isbn13 VARCHAR(13) NOT NULL REFERENCES books(isbn13) ON DELETE CASCADE,
                        rating REAL NOT NULL CHECK (rating >= 1.0 AND rating <= 5.0),
                        rating_source VARCHAR(50) NOT NULL, -- explicit, implicit_bookshelf, implicit_favorite, etc.
                        weight REAL NOT NULL DEFAULT 1.0, -- weight for this rating (explicit ratings have higher weights)
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, isbn13, rating_source)
                    );
                """)
                
                # Create indexes for faster lookups
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS ratings_user_id_idx ON ratings(user_id);
                    CREATE INDEX IF NOT EXISTS ratings_isbn13_idx ON ratings(isbn13);
                """)
                
                conn.commit()
                print("✅ Ratings table created successfully")
                return True
            else:
                print("ℹ️ Ratings table already exists")
                return True
    except Exception as e:
        print(f"❌ Error creating ratings table: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def add_rating(user_id, isbn13, rating, rating_source="explicit", weight=1.0):
    """
    Add or update a rating for a book by a user.
    
    Args:
        user_id: The ID of the user
        isbn13: The ISBN13 of the book
        rating: Rating value between 1 and 5
        rating_source: Source of the rating (explicit, implicit_bookshelf, implicit_favorite)
        weight: Weight of this rating (default 1.0)
        
    Returns:
        True if successful, False otherwise
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id, isbn13, rating_source) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    weight = EXCLUDED.weight,
                    updated_at = EXCLUDED.updated_at
                RETURNING id;
            """, (user_id, isbn13, rating, rating_source, weight, datetime.now(), datetime.now()))
            
            result = cur.fetchone()
            conn.commit()
            
            if result:
                return True
            else:
                return False
    except Exception as e:
        print(f"❌ Error adding rating: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def get_user_ratings(user_id, limit=None):
    """
    Get all ratings for a specific user.
    
    Args:
        user_id: The ID of the user
        limit: Optional limit on number of results
        
    Returns:
        List of user ratings
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return []
    
    try:
        with conn.cursor() as cur:
            query = """
                SELECT r.isbn13, r.rating, r.rating_source, r.weight, r.created_at, b.title, b.authors
                FROM ratings r
                JOIN books b ON r.isbn13 = b.isbn13
                WHERE r.user_id = %s
                ORDER BY r.updated_at DESC
            """
            
            if limit:
                query += f" LIMIT {int(limit)}"
                
            cur.execute(query, (user_id,))
            results = cur.fetchall()
            
            ratings = []
            for row in results:
                ratings.append({
                    "isbn13": row[0],
                    "rating": row[1],
                    "rating_source": row[2],
                    "weight": row[3],
                    "created_at": row[4],
                    "title": row[5],
                    "authors": row[6]
                })
            
            return ratings
    except Exception as e:
        print(f"❌ Error getting user ratings: {e}")
        traceback.print_exc()
        return []
    finally:
        conn.close()

def get_book_ratings(isbn13, limit=None):
    """
    Get all ratings for a specific book.
    
    Args:
        isbn13: The ISBN13 of the book
        limit: Optional limit on number of results
        
    Returns:
        List of book ratings
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return []
    
    try:
        with conn.cursor() as cur:
            query = """
                SELECT r.user_id, r.rating, r.rating_source, r.weight, r.created_at
                FROM ratings r
                WHERE r.isbn13 = %s
                ORDER BY r.updated_at DESC
            """
            
            if limit:
                query += f" LIMIT {int(limit)}"
                
            cur.execute(query, (isbn13,))
            results = cur.fetchall()
            
            ratings = []
            for row in results:
                ratings.append({
                    "user_id": row[0],
                    "rating": row[1],
                    "rating_source": row[2],
                    "weight": row[3],
                    "created_at": row[4]
                })
            
            return ratings
    except Exception as e:
        print(f"❌ Error getting book ratings: {e}")
        traceback.print_exc()
        return []
    finally:
        conn.close()

def sync_implicit_ratings():
    """
    Sync implicit ratings from user interactions (bookshelf, favorites).
    This function uses the user_item_interactions view.
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # First, check if user_item_interactions view exists
            cur.execute("SELECT to_regclass('public.user_item_interactions')")
            view_exists = cur.fetchone()[0]
            
            if not view_exists:
                print("❌ user_item_interactions view does not exist. Run create_interactions_view.py first.")
                return False
            
            # Insert ratings from bookshelf
            cur.execute("""
                INSERT INTO ratings (user_id, isbn13, rating, rating_source, weight, created_at, updated_at)
                SELECT 
                    user_id, 
                    isbn13, 
                    COALESCE(explicit_rating, implicit_rating) as rating,
                    CASE
                        WHEN explicit_rating IS NOT NULL THEN 'explicit_bookshelf'
                        ELSE 'implicit_' || source 
                    END as rating_source,
                    CASE
                        WHEN explicit_rating IS NOT NULL THEN 2.0
                        ELSE 1.0
                    END as weight,
                    interaction_date as created_at,
                    last_interaction as updated_at
                FROM user_item_interactions
                ON CONFLICT (user_id, isbn13, rating_source) DO UPDATE SET
                    rating = EXCLUDED.rating,
                    weight = EXCLUDED.weight,
                    updated_at = EXCLUDED.updated_at
            """)
            
            count = cur.rowcount
            conn.commit()
            print(f"✅ Synced {count} implicit ratings from user interactions")
            return True
    except Exception as e:
        print(f"❌ Error syncing implicit ratings: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def delete_rating(user_id, isbn13, rating_source="explicit"):
    """
    Delete a rating for a book by a user.
    
    Args:
        user_id: The ID of the user
        isbn13: The ISBN13 of the book
        rating_source: Source of the rating
        
    Returns:
        True if successful, False otherwise
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM ratings
                WHERE user_id = %s AND isbn13 = %s AND rating_source = %s
                RETURNING id;
            """, (user_id, isbn13, rating_source))
            
            result = cur.fetchone()
            conn.commit()
            
            if result:
                return True
            else:
                return False
    except Exception as e:
        print(f"❌ Error deleting rating: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def get_average_rating(isbn13):
    """
    Get the average rating for a book.
    
    Args:
        isbn13: The ISBN13 of the book
        
    Returns:
        Average rating (float) or None if no ratings
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return None
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT AVG(rating * weight) / AVG(weight) as weighted_avg
                FROM ratings
                WHERE isbn13 = %s
            """, (isbn13,))
            
            result = cur.fetchone()
            if result and result[0]:
                return float(result[0])
            else:
                return None
    except Exception as e:
        print(f"❌ Error getting average rating: {e}")
        traceback.print_exc()
        return None
    finally:
        conn.close()

if __name__ == "__main__":
    # Create the ratings table
    success = create_ratings_table()
    
    if success:
        # Sync implicit ratings from user interactions
        sync_implicit_ratings()
        
    print("Ratings table setup complete.")