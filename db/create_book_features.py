import os
import psycopg
import traceback
import numpy as np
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

def create_book_features_table():
    """Create the book_features table if it doesn't exist."""
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        with conn.cursor() as cur:
            # Check if the table already exists
            cur.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'book_features')")
            table_exists = cur.fetchone()[0]
            
            if not table_exists:
                # Create the table with IF NOT EXISTS for extra safety
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS book_features (
                        isbn13 VARCHAR(13) PRIMARY KEY REFERENCES books(isbn13) ON DELETE CASCADE,
                        author_vector REAL[] NOT NULL,      -- Numeric representation of authors 
                        category_vector REAL[] NOT NULL,    -- Numeric representation of categories
                        emotion_vector REAL[] NOT NULL,     -- Normalized emotion values 
                        published_year_norm REAL,          -- Normalized published year
                        num_pages_norm REAL,               -- Normalized number of pages
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                conn.commit()
                print("✅ Book Features table created successfully")
                return True
            else:
                print("ℹ️ Book Features table already exists")
                return True
    except Exception as e:
        print(f"❌ Error creating book features table: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def extract_and_store_book_features():
    """
    Extract features from books and store them in the book_features table.
    This includes:
    - Author vectors (one-hot encoding)
    - Category vectors (one-hot encoding)
    - Emotion vectors (normalized emotion values)
    - Normalized published year
    - Normalized number of pages
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        # Step 1: Get all unique authors and categories
        with conn.cursor() as cur:
            cur.execute("SELECT authors FROM books WHERE authors IS NOT NULL")
            all_authors = cur.fetchall()
            
            cur.execute("SELECT simple_categories FROM books WHERE simple_categories IS NOT NULL")
            all_categories = cur.fetchall()
            
            # Extract unique authors
            unique_authors = set()
            for author_row in all_authors:
                author_str = author_row[0]
                if author_str:
                    # Split multiple authors and add each one
                    authors = [a.strip() for a in author_str.split(',')]
                    for author in authors:
                        if author:  # Skip empty strings
                            unique_authors.add(author.lower())
            
            # Extract unique categories
            unique_categories = set()
            for category_row in all_categories:
                category_str = category_row[0]
                if category_str:
                    # Split multiple categories and add each one
                    categories = [c.strip() for c in category_str.split(',')]
                    for category in categories:
                        if category:  # Skip empty strings
                            unique_categories.add(category.lower())
            
            # Convert sets to sorted lists for consistent indexing
            author_list = sorted(list(unique_authors))
            category_list = sorted(list(unique_categories))
            
            print(f"Found {len(author_list)} unique authors and {len(category_list)} unique categories")
            
            # Step 2: Get statistics for normalization
            cur.execute("SELECT MIN(published_year), MAX(published_year) FROM books WHERE published_year IS NOT NULL")
            min_year, max_year = cur.fetchone()
            year_range = max_year - min_year if min_year and max_year else 1
            
            cur.execute("SELECT MIN(num_pages), MAX(num_pages) FROM books WHERE num_pages IS NOT NULL")
            min_pages, max_pages = cur.fetchone()
            pages_range = max_pages - min_pages if min_pages and max_pages else 1
            
            # Step 3: Process each book
            cur.execute("""
                SELECT 
                    isbn13, authors, simple_categories, published_year, num_pages,
                    anger, disgust, fear, joy, sadness, surprise, neutral
                FROM books
                WHERE isbn13 IS NOT NULL
            """)
            
            all_books = cur.fetchall()
            print(f"Processing {len(all_books)} books...")
            
            batch_size = 100
            processed = 0
            
            # Process books in batches
            for i in range(0, len(all_books), batch_size):
                batch = all_books[i:i+batch_size]
                batch_data = []
                
                for book in batch:
                    isbn13 = book[0]
                    authors_str = book[1] or ""
                    categories_str = book[2] or ""
                    published_year = book[3]
                    num_pages = book[4]
                    emotions = book[5:12]  # anger, disgust, fear, joy, sadness, surprise, neutral
                    
                    # Create author vector (one-hot encoding)
                    author_vector = np.zeros(len(author_list))
                    if authors_str:
                        book_authors = [a.strip().lower() for a in authors_str.split(',')]
                        for author in book_authors:
                            if author in author_list:
                                author_vector[author_list.index(author)] = 1
                    
                    # Create category vector (one-hot encoding)
                    category_vector = np.zeros(len(category_list))
                    if categories_str:
                        book_categories = [c.strip().lower() for c in categories_str.split(',')]
                        for category in book_categories:
                            if category in category_list:
                                category_vector[category_list.index(category)] = 1
                    
                    # Create emotion vector (normalized)
                    emotion_vector = np.zeros(7)
                    for j, emotion in enumerate(emotions):
                        if emotion is not None:
                            emotion_vector[j] = emotion
                    
                    # If sum is 0, add a small value to neutral to avoid division by zero
                    if np.sum(emotion_vector) == 0:
                        emotion_vector[-1] = 0.1
                        
                    # Normalize emotion vector to sum to 1
                    emotion_vector = emotion_vector / np.sum(emotion_vector)
                    
                    # Normalize published year and num pages
                    published_year_norm = ((published_year - min_year) / year_range) if published_year else None
                    num_pages_norm = ((num_pages - min_pages) / pages_range) if num_pages else None
                    
                    # Add to batch data
                    batch_data.append((
                        isbn13,
                        author_vector.tolist(),
                        category_vector.tolist(),
                        emotion_vector.tolist(),
                        published_year_norm,
                        num_pages_norm,
                        datetime.now(),
                        datetime.now()
                    ))
                
                # Execute batch insert
                cur.executemany("""
                    INSERT INTO book_features (
                        isbn13, author_vector, category_vector, emotion_vector,
                        published_year_norm, num_pages_norm, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (isbn13) DO UPDATE SET
                        author_vector = EXCLUDED.author_vector,
                        category_vector = EXCLUDED.category_vector,
                        emotion_vector = EXCLUDED.emotion_vector,
                        published_year_norm = EXCLUDED.published_year_norm,
                        num_pages_norm = EXCLUDED.num_pages_norm,
                        updated_at = EXCLUDED.updated_at
                """, batch_data)
                
                conn.commit()
                processed += len(batch)
                print(f"Processed {processed} / {len(all_books)} books")
            
            print("✅ Book features extraction and storage complete")
            return True
    except Exception as e:
        print(f"❌ Error extracting and storing book features: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def get_book_features(isbn13):
    """
    Get the features for a specific book.
    
    Args:
        isbn13: The ISBN13 of the book
        
    Returns:
        Dictionary with book features or None if not found
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return None
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    author_vector, category_vector, emotion_vector,
                    published_year_norm, num_pages_norm
                FROM book_features
                WHERE isbn13 = %s
            """, (isbn13,))
            
            result = cur.fetchone()
            if not result:
                return None
                
            return {
                "isbn13": isbn13,
                "author_vector": result[0],
                "category_vector": result[1],
                "emotion_vector": result[2],
                "published_year_norm": result[3],
                "num_pages_norm": result[4]
            }
    except Exception as e:
        print(f"❌ Error getting book features: {e}")
        traceback.print_exc()
        return None
    finally:
        conn.close()

if __name__ == "__main__":
    # Create the book_features table
    success = create_book_features_table()
    
    if success:
        # Extract and store book features
        extract_and_store_book_features()
        
    print("Book features setup complete.")