import os
import psycopg
import traceback
import numpy as np
from dotenv import load_dotenv
from datetime import datetime
import pandas as pd
from scipy.sparse.linalg import svds
from sklearn.metrics.pairwise import cosine_similarity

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

def create_similarity_matrices_table():
    """Create tables for storing similarity matrices."""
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
                # Alternative method to check columns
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
            
            # Check if the item similarity table already exists
            cur.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'item_similarity')")
            item_table_exists = cur.fetchone()[0]
            
            if not item_table_exists:
                # Create table for item-item similarity matrix
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS item_similarity (
                        isbn13_1 VARCHAR(13) NOT NULL REFERENCES books(isbn13) ON DELETE CASCADE,
                        isbn13_2 VARCHAR(13) NOT NULL REFERENCES books(isbn13) ON DELETE CASCADE,
                        similarity REAL NOT NULL,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (isbn13_1, isbn13_2)
                    );
                """)
                
                # Create indexes for faster lookups
                cur.execute("CREATE INDEX IF NOT EXISTS item_similarity_isbn13_1_idx ON item_similarity(isbn13_1);")
                cur.execute("CREATE INDEX IF NOT EXISTS item_similarity_isbn13_2_idx ON item_similarity(isbn13_2);")
                print("✅ Item Similarity table created successfully")
            else:
                print("ℹ️ Item Similarity table already exists")
            
            # Check if the user similarity table already exists
            cur.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'user_similarity')")
            user_table_exists = cur.fetchone()[0]
            
            if not user_table_exists:
                # Create table for user-user similarity matrix
                cur.execute(f"""
                    CREATE TABLE IF NOT EXISTS user_similarity (
                        user_id_1 UUID NOT NULL REFERENCES users({user_id_column}) ON DELETE CASCADE,
                        user_id_2 UUID NOT NULL REFERENCES users({user_id_column}) ON DELETE CASCADE,
                        similarity REAL NOT NULL,
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (user_id_1, user_id_2)
                    );
                """)
                
                # Create indexes for faster lookups
                cur.execute("CREATE INDEX IF NOT EXISTS user_similarity_user_id_1_idx ON user_similarity(user_id_1);")
                cur.execute("CREATE INDEX IF NOT EXISTS user_similarity_user_id_2_idx ON user_similarity(user_id_2);")
                print("✅ User Similarity table created successfully")
            else:
                print("ℹ️ User Similarity table already exists")
            
            conn.commit()
            return True
    except Exception as e:
        print(f"❌ Error creating similarity matrices tables: {e}")
        traceback.print_exc()
        conn.rollback()
        return False
    finally:
        conn.close()

def compute_item_similarity_matrix():
    """
    Compute and store item-item similarity matrix using collaborative filtering.
    Uses SVD (Singular Value Decomposition) to reduce dimensions.
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        # Step 1: Get all ratings from the database
        query = """
            SELECT user_id, isbn13, rating, weight
            FROM ratings
            WHERE rating IS NOT NULL AND user_id IS NOT NULL AND isbn13 IS NOT NULL
        """
        
        ratings_df = pd.read_sql_query(query, conn)
        
        if len(ratings_df) == 0:
            print("No ratings found, cannot compute similarity matrix")
            return False
        
        print(f"Loaded {len(ratings_df)} ratings")
        
        # Apply weights to ratings
        ratings_df['weighted_rating'] = ratings_df['rating'] * ratings_df['weight']
        
        # Create user-item matrix
        user_item_matrix = pd.pivot_table(
            ratings_df,
            values='weighted_rating',
            index='user_id',
            columns='isbn13',
            fill_value=0
        )
        
        print(f"User-item matrix shape: {user_item_matrix.shape}")
        
        # Convert to numpy array
        matrix = user_item_matrix.values
        
        # Calculate mean ratings per user for normalization
        user_ratings_mean = np.mean(matrix, axis=1)
        
        # Normalize matrix by subtracting mean rating for each user
        matrix_normalized = matrix - user_ratings_mean.reshape(-1, 1)
        
        # Fill NaN values with 0
        matrix_normalized = np.nan_to_num(matrix_normalized)
        
        # Number of latent factors (adjust based on matrix size)
        k = min(50, min(matrix.shape) - 1)
        
        # Apply SVD
        U, sigma, Vt = svds(matrix_normalized, k=k)
        
        # Convert sigma to diagonal matrix
        sigma = np.diag(sigma)
        
        # Calculate predicted ratings
        predicted_ratings = np.dot(np.dot(U, sigma), Vt) + user_ratings_mean.reshape(-1, 1)
        
        # Convert back to DataFrame
        predicted_df = pd.DataFrame(
            predicted_ratings,
            index=user_item_matrix.index,
            columns=user_item_matrix.columns
        )
        
        # Calculate item-item similarity matrix using cosine similarity
        print("Computing item-item cosine similarity...")
        item_similarity = cosine_similarity(predicted_df.T)
        
        # Convert to DataFrame for easier manipulation
        item_similarity_df = pd.DataFrame(
            item_similarity,
            index=predicted_df.columns,
            columns=predicted_df.columns
        )
        
        # Prepare data for database insertion
        print("Preparing similarity data for insertion...")
        similarity_data = []
        
        # Get list of all books
        books = list(predicted_df.columns)
        n_books = len(books)
        
        for i in range(n_books):
            for j in range(i+1, n_books):  # Only store upper triangle to avoid duplicates
                isbn13_1 = books[i]
                isbn13_2 = books[j]
                sim_score = item_similarity_df.iloc[i, j]
                
                # Only store meaningful similarities (threshold can be adjusted)
                if sim_score > 0.1:
                    similarity_data.append((isbn13_1, isbn13_2, float(sim_score), datetime.now(), datetime.now()))
                    # Also store the reverse relationship
                    similarity_data.append((isbn13_2, isbn13_1, float(sim_score), datetime.now(), datetime.now()))
        
        print(f"Generated {len(similarity_data)} similarity pairs")
        
        # Insert data in batches
        batch_size = 1000
        with conn.cursor() as cur:
            # First, clear existing data
            cur.execute("DELETE FROM item_similarity")
            
            # Insert in batches
            for i in range(0, len(similarity_data), batch_size):
                batch = similarity_data[i:i+batch_size]
                
                # Create placeholders for each row
                placeholders = [f"(%s,%s,%s,%s,%s)" for _ in batch]
                query = f"""
                    INSERT INTO item_similarity (isbn13_1, isbn13_2, similarity, created_at, updated_at)
                    VALUES {','.join(placeholders)}
                    ON CONFLICT (isbn13_1, isbn13_2) DO UPDATE SET
                        similarity = EXCLUDED.similarity,
                        updated_at = EXCLUDED.updated_at
                """
                
                # Flatten the batch of tuples for execute
                flat_data = [item for tup in batch for item in tup]
                cur.execute(query, flat_data)
                
                conn.commit()
                print(f"Inserted batch {i//batch_size + 1}/{(len(similarity_data) + batch_size - 1)//batch_size}")
        
        print("✅ Item similarity matrix computed and stored successfully")
        return True
    except Exception as e:
        print(f"❌ Error computing item similarity matrix: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def compute_user_similarity_matrix():
    """
    Compute and store user-user similarity matrix using collaborative filtering.
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return False
    
    try:
        # Step 1: Get all ratings from the database
        query = """
            SELECT user_id, isbn13, rating, weight
            FROM ratings
            WHERE rating IS NOT NULL AND user_id IS NOT NULL AND isbn13 IS NOT NULL
        """
        
        ratings_df = pd.read_sql_query(query, conn)
        
        if len(ratings_df) == 0:
            print("No ratings found, cannot compute similarity matrix")
            return False
        
        print(f"Loaded {len(ratings_df)} ratings")
        
        # Apply weights to ratings
        ratings_df['weighted_rating'] = ratings_df['rating'] * ratings_df['weight']
        
        # Create user-item matrix
        user_item_matrix = pd.pivot_table(
            ratings_df,
            values='weighted_rating',
            index='user_id',
            columns='isbn13',
            fill_value=0
        )
        
        print(f"User-item matrix shape: {user_item_matrix.shape}")
        
        # Calculate user-user similarity matrix using cosine similarity
        print("Computing user-user cosine similarity...")
        user_similarity = cosine_similarity(user_item_matrix)
        
        # Convert to DataFrame for easier manipulation
        user_similarity_df = pd.DataFrame(
            user_similarity,
            index=user_item_matrix.index,
            columns=user_item_matrix.index
        )
        
        # Prepare data for database insertion
        print("Preparing similarity data for insertion...")
        similarity_data = []
        
        # Get list of all users
        users = list(user_item_matrix.index)
        n_users = len(users)
        
        for i in range(n_users):
            for j in range(i+1, n_users):  # Only store upper triangle to avoid duplicates
                user_id_1 = users[i]
                user_id_2 = users[j]
                sim_score = user_similarity_df.iloc[i, j]
                
                # Only store meaningful similarities (threshold can be adjusted)
                if sim_score > 0.1:
                    similarity_data.append((user_id_1, user_id_2, float(sim_score), datetime.now(), datetime.now()))
                    # Also store the reverse relationship
                    similarity_data.append((user_id_2, user_id_1, float(sim_score), datetime.now(), datetime.now()))
        
        print(f"Generated {len(similarity_data)} similarity pairs")
        
        # Insert data in batches
        batch_size = 1000
        with conn.cursor() as cur:
            # First, clear existing data
            cur.execute("DELETE FROM user_similarity")
            
            # Insert in batches
            for i in range(0, len(similarity_data), batch_size):
                batch = similarity_data[i:i+batch_size]
                
                # Create placeholders for each row
                placeholders = [f"(%s,%s,%s,%s,%s)" for _ in batch]
                query = f"""
                    INSERT INTO user_similarity (user_id_1, user_id_2, similarity, created_at, updated_at)
                    VALUES {','.join(placeholders)}
                    ON CONFLICT (user_id_1, user_id_2) DO UPDATE SET
                        similarity = EXCLUDED.similarity,
                        updated_at = EXCLUDED.updated_at
                """
                
                # Flatten the batch of tuples for execute
                flat_data = [item for tup in batch for item in tup]
                cur.execute(query, flat_data)
                
                conn.commit()
                print(f"Inserted batch {i//batch_size + 1}/{(len(similarity_data) + batch_size - 1)//batch_size}")
        
        print("✅ User similarity matrix computed and stored successfully")
        return True
    except Exception as e:
        print(f"❌ Error computing user similarity matrix: {e}")
        traceback.print_exc()
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()

def get_similar_items(isbn13, limit=10, threshold=0.3):
    """
    Get similar items for a given book ISBN13.
    
    Args:
        isbn13: The ISBN13 of the book
        limit: Maximum number of similar items to return
        threshold: Minimum similarity score threshold
        
    Returns:
        List of similar items with similarity scores
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return []
    
    try:
        with conn.cursor() as cur:
            query = """
                SELECT s.isbn13_2, s.similarity, b.title, b.authors, b.thumbnail
                FROM item_similarity s
                JOIN books b ON s.isbn13_2 = b.isbn13
                WHERE s.isbn13_1 = %s AND s.similarity >= %s
                ORDER BY s.similarity DESC
                LIMIT %s
            """
            
            cur.execute(query, (isbn13, threshold, limit))
            results = cur.fetchall()
            
            similar_items = []
            for row in results:
                similar_items.append({
                    "isbn13": row[0],
                    "similarity": row[1],
                    "title": row[2],
                    "authors": row[3],
                    "thumbnail": row[4]
                })
            
            return similar_items
    except Exception as e:
        print(f"❌ Error getting similar items: {e}")
        traceback.print_exc()
        return []
    finally:
        conn.close()

def get_similar_users(user_id, limit=10, threshold=0.3):
    """
    Get similar users for a given user ID.
    
    Args:
        user_id: The ID of the user
        limit: Maximum number of similar users to return
        threshold: Minimum similarity score threshold
        
    Returns:
        List of similar users with similarity scores
    """
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return []
    
    try:
        with conn.cursor() as cur:
            query = """
                SELECT s.user_id_2, s.similarity, u.username
                FROM user_similarity s
                JOIN users u ON s.user_id_2 = u.id
                WHERE s.user_id_1 = %s AND s.similarity >= %s
                ORDER BY s.similarity DESC
                LIMIT %s
            """
            
            cur.execute(query, (user_id, threshold, limit))
            results = cur.fetchall()
            
            similar_users = []
            for row in results:
                similar_users.append({
                    "user_id": row[0],
                    "similarity": row[1],
                    "username": row[2]
                })
            
            return similar_users
    except Exception as e:
        print(f"❌ Error getting similar users: {e}")
        traceback.print_exc()
        return []
    finally:
        conn.close()

if __name__ == "__main__":
    # Create similarity matrices tables
    success = create_similarity_matrices_table()
    
    if success:
        # Compute and store item similarity matrix
        compute_item_similarity_matrix()
        
        # Compute and store user similarity matrix
        compute_user_similarity_matrix()
        
    print("Similarity matrices setup complete.")