from typing import List, Dict, Any, Optional, Tuple, Set
import numpy as np
import logging
import pandas as pd
from datetime import datetime, timedelta
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
from app.core.database import get_db_connection
from app.schemas.book import Book

logger = logging.getLogger(__name__)

class CollaborativeFilteringService:
    """
    Service for collaborative filtering based book recommendations.
    Supports both item-based and user-based collaborative filtering.
    """
    
    def __init__(self):
        """Initialize the collaborative filtering service."""
        self._initialized = False
    
    async def _ensure_metadata_table(self):
        """Ensure similarity_metadata table exists."""
        if self._initialized:
            return
            
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Create metadata table if it doesn't exist
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS similarity_metadata (
                            type VARCHAR(10) PRIMARY KEY,
                            last_computed TIMESTAMP NOT NULL,
                            total_pairs INTEGER NOT NULL DEFAULT 0,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )
                    """)
                    
                    # Create similarity tables if they don't exist
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS item_similarity (
                            isbn13_1 VARCHAR(13) NOT NULL,
                            isbn13_2 VARCHAR(13) NOT NULL,
                            similarity FLOAT NOT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            PRIMARY KEY (isbn13_1, isbn13_2)
                        )
                    """)
                    
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS user_similarity (
                            user_id_1 VARCHAR(255) NOT NULL,
                            user_id_2 VARCHAR(255) NOT NULL,
                            similarity FLOAT NOT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            PRIMARY KEY (user_id_1, user_id_2)
                        )
                    """)
                    
                    # Create indexes for better performance
                    await cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_item_sim_1 ON item_similarity (isbn13_1)"
                    )
                    await cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_item_sim_2 ON item_similarity (isbn13_2)"
                    )
                    await cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_user_sim_1 ON user_similarity (user_id_1)"
                    )
                    await cur.execute(
                        "CREATE INDEX IF NOT EXISTS idx_user_sim_2 ON user_similarity (user_id_2)"
                    )
                    
                    await conn.commit()
                    
            self._initialized = True
            logger.info("Similarity tables and indexes ensured")
            
        except Exception as e:
            logger.error(f"Error ensuring metadata table: {str(e)}")
            raise
    
    async def get_item_based_recommendations(self, isbn13: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get book recommendations based on item-item similarity.
        
        Args:
            isbn13: The ISBN13 of the book
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended books with similarity scores
        """
        await self._ensure_metadata_table()
        
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # First check if the book exists
                    book_check_query = "SELECT 1 FROM books WHERE isbn13 = %s"
                    await cur.execute(book_check_query, (isbn13,))
                    if not await cur.fetchone():
                        logger.warning(f"Book with ISBN13 {isbn13} not found")
                        return []
                    
                    # Get item-based recommendations with additional metadata
                    # Only recommend books that exist in favorites table (books that users have favorited)
                    query = """
                        SELECT 
                            s.isbn13_2,
                            s.similarity,
                            b.title,
                            b.authors,
                            b.thumbnail,
                            b.description,
                            COALESCE(r.avg_rating, 0) as average_rating,
                            COALESCE(f_stats.num_favorites, 0) as num_favorites
                        FROM item_similarity s
                        JOIN books b ON s.isbn13_2 = b.isbn13
                        JOIN (
                            SELECT DISTINCT isbn13
                            FROM favorites
                        ) f ON s.isbn13_2 = f.isbn13
                        LEFT JOIN (
                            SELECT 
                                isbn13,
                                COUNT(DISTINCT user_id) as num_favorites
                            FROM favorites
                            GROUP BY isbn13
                        ) f_stats ON s.isbn13_2 = f_stats.isbn13
                        LEFT JOIN (
                            SELECT 
                                isbn13,
                                AVG(rating) as avg_rating
                            FROM ratings
                            GROUP BY isbn13
                        ) r ON s.isbn13_2 = r.isbn13
                        WHERE s.isbn13_1 = %s
                        ORDER BY s.similarity DESC, f_stats.num_favorites DESC NULLS LAST, r.avg_rating DESC NULLS LAST
                        LIMIT %s
                    """
                    
                    await cur.execute(query, (isbn13, limit))
                    results = await cur.fetchall()
            
            if not results:
                logger.warning(f"No similar books found for ISBN13 {isbn13}")
                return []
            
            recommendations = []
            for row in results:
                recommendations.append({
                    "isbn13": row['isbn13_2'],
                    "similarity": float(row['similarity']),
                    "title": row['title'],
                    "authors": row['authors'],
                    "thumbnail": row['thumbnail'],
                    "description": row['description'],
                    "average_rating": float(row['average_rating']) if row['average_rating'] else None,
                    "num_favorites": row['num_favorites']
                })
            
            return recommendations
        except Exception as e:
            logger.error(f"Error getting item-based recommendations for ISBN {isbn13}: {str(e)}")
            return []
    
    async def get_user_based_recommendations(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get personalized book recommendations based on user-user similarity.
        Uses proper collaborative filtering prediction formula.
        
        Args:
            user_id: The ID of the user
            limit: Maximum number of recommendations to return
            
        Returns:
            List of recommended books with prediction scores
        """
        await self._ensure_metadata_table()
        
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get target user's baseline rating
                    user_baseline_query = """
                        SELECT AVG(rating) as baseline_rating
                        FROM ratings
                        WHERE user_id = %s
                    """
                    await cur.execute(user_baseline_query, (user_id,))
                    user_baseline_result = await cur.fetchone()
                    user_baseline = user_baseline_result['baseline_rating'] if user_baseline_result['baseline_rating'] else 3.0
                    
                    # Get books the user has already rated
                    user_rated_books_query = """
                        SELECT isbn13
                        FROM ratings
                        WHERE user_id = %s
                    """
                    await cur.execute(user_rated_books_query, (user_id,))
                    user_rated_books = await cur.fetchall()
                    user_rated_isbns = {row['isbn13'] for row in user_rated_books}
                    
                    # Get similar users and their ratings for books the target user hasn't read
                    # This optimized query does everything in one go
                    recommendations_query = """
                        WITH similar_users AS (
                            SELECT user_id_2, similarity
                            FROM user_similarity
                            WHERE user_id_1 = %s
                            ORDER BY similarity DESC
                            LIMIT 50
                        ),
                        user_baselines AS (
                            SELECT r.user_id, AVG(r.rating) as baseline_rating
                            FROM ratings r
                            JOIN similar_users su ON r.user_id = su.user_id_2
                            GROUP BY r.user_id
                        ),
                        candidate_books AS (
                            SELECT 
                                r.isbn13,
                                r.user_id,
                                r.rating,
                                su.similarity,
                                COALESCE(ub.baseline_rating, 3.0) as user_baseline,
                                b.title,
                                b.authors,
                                b.thumbnail,
                                b.description
                            FROM ratings r
                            JOIN similar_users su ON r.user_id = su.user_id_2
                            JOIN books b ON r.isbn13 = b.isbn13
                            LEFT JOIN user_baselines ub ON r.user_id = ub.user_id
                            WHERE r.isbn13 NOT IN (
                                SELECT isbn13 FROM ratings WHERE user_id = %s
                            )
                        )
                        SELECT 
                            isbn13,
                            title,
                            authors,
                            thumbnail,
                            description,
                            SUM(similarity * (rating - user_baseline)) as numerator,
                            SUM(ABS(similarity)) as denominator,
                            COUNT(*) as num_similar_users
                        FROM candidate_books
                        GROUP BY isbn13, title, authors, thumbnail, description
                        HAVING SUM(ABS(similarity)) > 0 AND COUNT(*) >= 2
                        ORDER BY (SUM(similarity * (rating - user_baseline)) / SUM(ABS(similarity))) DESC
                        LIMIT %s
                    """
                    
                    await cur.execute(recommendations_query, (user_id, user_id, limit * 2))
                    results = await cur.fetchall()
            
            recommendations = []
            for row in results:
                # Calculate predicted rating using collaborative filtering formula
                if row['denominator'] > 0:
                    predicted_rating = user_baseline + (row['numerator'] / row['denominator'])
                    # Normalize prediction to 0-1 similarity score
                    similarity_score = min(max(predicted_rating / 5.0, 0.0), 1.0)
                    
                    recommendations.append({
                        "isbn13": row['isbn13'],
                        "title": row['title'],
                        "authors": row['authors'],
                        "thumbnail": row['thumbnail'],
                        "description": row['description'],
                        "similarity": similarity_score,
                        "predicted_rating": predicted_rating,
                        "num_similar_users": row['num_similar_users']
                    })
            
            return recommendations[:limit]
        except Exception as e:
            logger.error(f"Error getting user-based recommendations: {str(e)}")
            return []
    
    async def get_popular_books(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get popular books based on ratings.
        
        Args:
            limit: Maximum number of books to return
            
        Returns:
            List of popular books with average ratings
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Optimized query that doesn't group by text fields
                    query = """
                        WITH book_stats AS (
                            SELECT 
                                r.isbn13,
                                AVG(r.rating) as avg_rating,
                                COUNT(DISTINCT r.user_id) as num_ratings
                            FROM ratings r
                            GROUP BY r.isbn13
                            HAVING COUNT(DISTINCT r.user_id) >= 5
                        )
                        SELECT 
                            bs.isbn13,
                            b.title,
                            b.authors,
                            b.thumbnail,
                            b.description,
                            bs.avg_rating,
                            bs.num_ratings
                        FROM book_stats bs
                        JOIN books b ON bs.isbn13 = b.isbn13
                        ORDER BY bs.avg_rating DESC, bs.num_ratings DESC
                        LIMIT %s
                    """
                    
                    await cur.execute(query, (limit,))
                    results = await cur.fetchall()
            
            if not results:
                logger.warning("No popular books found")
                return []
            
            popular_books = []
            for row in results:
                popular_books.append({
                    "isbn13": row['isbn13'],
                    "title": row['title'],
                    "authors": row['authors'],
                    "thumbnail": row['thumbnail'],
                    "description": row['description'],
                    "average_rating": float(row['avg_rating']),
                    "num_ratings": row['num_ratings']
                })
            
            return popular_books
        except Exception as e:
            logger.error(f"Error getting popular books: {str(e)}")
            return []

    async def log_user_item_matrix(self, max_users: int = 10, max_items: int = 10) -> None:
        """
        Log the user-item rating matrix for visualization.
        
        Args:
            max_users: Maximum number of users to include
            max_items: Maximum number of items (books) to include
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get top users with most ratings
                    users_query = """
                        SELECT user_id, COUNT(*) as rating_count
                        FROM ratings
                        GROUP BY user_id
                        ORDER BY rating_count DESC
                        LIMIT %s
                    """
                    await cur.execute(users_query, (max_users,))
                    top_users = await cur.fetchall()
                    user_ids = [user['user_id'] for user in top_users]
                    
                    # Get top books with most ratings
                    items_query = """
                        SELECT r.isbn13, b.title, COUNT(*) as rating_count
                        FROM ratings r
                        JOIN books b ON r.isbn13 = b.isbn13
                        GROUP BY r.isbn13, b.title
                        ORDER BY rating_count DESC
                        LIMIT %s
                    """
                    await cur.execute(items_query, (max_items,))
                    top_items = await cur.fetchall()
                    item_ids = [item['isbn13'] for item in top_items]
                    item_titles = {item['isbn13']: item['title'] for item in top_items}
                    
                    # Get ratings for the selected users and items
                    ratings_query = """
                        SELECT user_id, isbn13, rating
                        FROM ratings
                        WHERE user_id = ANY(%s) AND isbn13 = ANY(%s)
                    """
                    await cur.execute(ratings_query, (user_ids, item_ids))
                    ratings = await cur.fetchall()
            
            # Build the matrix representation
            matrix = {}
            for user_id in user_ids:
                matrix[user_id] = {}
                for item_id in item_ids:
                    matrix[user_id][item_id] = None
            
            for rating in ratings:
                user_id = rating['user_id']
                item_id = rating['isbn13']
                if user_id in matrix and item_id in matrix[user_id]:
                    matrix[user_id][item_id] = rating['rating']
            
            # Log the matrix in a readable format
            logger.info("User-Item Rating Matrix:")
            header = "User ID\t" + "\t".join([f"{str(item_id)[:6]}..." for item_id in item_ids])
            logger.info(header)
            
            for user_id in user_ids:
                user_id_str = str(user_id)
                row = f"{user_id_str[:6]}...\t"
                row += "\t".join([str(matrix[user_id][item_id]) if matrix[user_id][item_id] else "-" for item_id in item_ids])
                logger.info(row)
            
            # Also log with book titles for better readability
            logger.info("\nUser-Item Rating Matrix (with book titles):")
            header = "User ID\t" + "\t".join([f"{str(item_titles[item_id])[:15]}..." for item_id in item_ids])
            logger.info(header)
            
            for user_id in user_ids:
                user_id_str = str(user_id)
                row = f"{user_id_str[:6]}...\t"
                row += "\t".join([str(matrix[user_id][item_id]) if matrix[user_id][item_id] else "-" for item_id in item_ids])
                logger.info(row)
                
        except Exception as e:
            logger.error(f"Error logging user-item matrix: {str(e)}")
    
    async def compute_item_similarity(self, threshold: float = 0.1) -> Dict[str, Any]:
        """
        Compute item-item similarity based on user ratings using cosine similarity.
        
        Args:
            threshold: Minimum similarity score to store (to reduce storage)
            
        Returns:
            Dictionary with computation statistics
        """
        start_time = datetime.now()
        logger.info(f"[STEP 1] Starting item similarity computation at {start_time}")
        
        try:
            # Step 1: Load ratings
            logger.info("[STEP 1.1] Loading ratings from database...")
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get all ratings
                    ratings_query = """
                        SELECT user_id, isbn13, rating 
                        FROM ratings 
                        WHERE rating IS NOT NULL
                        ORDER BY user_id, isbn13
                    """
                    await cur.execute(ratings_query)
                    ratings = await cur.fetchall()
                    
            step1_time = datetime.now()
            logger.info(f"[STEP 1.2] Loaded {len(ratings)} ratings in {(step1_time - start_time).total_seconds():.2f}s")
                    
            if len(ratings) < 2:
                return {"status": "error", "message": "Insufficient rating data"}
            
            # Step 2: Convert to DataFrame
            logger.info("[STEP 2] Converting to DataFrame...")
            df = pd.DataFrame(ratings)
            step2_time = datetime.now()
            logger.info(f"[STEP 2] DataFrame created in {(step2_time - step1_time).total_seconds():.2f}s")
            logger.info(f"DataFrame shape: {df.shape}, Memory usage: {df.memory_usage().sum() / 1024 / 1024:.2f} MB")
            
            # Step 3: Create pivot table
            logger.info("[STEP 3] Creating user-item pivot table...")
            unique_users = df['user_id'].nunique()
            unique_books = df['isbn13'].nunique()
            logger.info(f"Unique users: {unique_users}, Unique books: {unique_books}, Expected matrix size: {unique_users}x{unique_books}")
            
            user_item_matrix = df.pivot_table(
                index='user_id', 
                columns='isbn13', 
                values='rating', 
                fill_value=0
            )
            step3_time = datetime.now()
            logger.info(f"[STEP 3] Pivot table created in {(step3_time - step2_time).total_seconds():.2f}s")
            logger.info(f"User-item matrix shape: {user_item_matrix.shape}")
            
            # Step 4: Transpose to item-user matrix
            logger.info("[STEP 4] Transposing to item-user matrix...")
            item_user_matrix = user_item_matrix.T
            step4_time = datetime.now()
            logger.info(f"[STEP 4] Transpose completed in {(step4_time - step3_time).total_seconds():.2f}s")
            logger.info(f"Item-user matrix shape: {item_user_matrix.shape}")
            
            # Step 5: Compute cosine similarity
            logger.info("[STEP 5] Computing cosine similarity matrix...")
            logger.info(f"About to compute similarity for {item_user_matrix.shape[0]} items")
            
            # Add memory check before similarity computation
            matrix_size_mb = (item_user_matrix.shape[0] ** 2 * 8) / 1024 / 1024  # 8 bytes per float64
            logger.info(f"Expected similarity matrix size: {matrix_size_mb:.2f} MB")
            
            if matrix_size_mb > 1000:  # If > 1GB
                logger.warning(f"Large matrix detected ({matrix_size_mb:.2f} MB). This may take a while...")
            
            similarity_matrix = cosine_similarity(item_user_matrix.values)
            step5_time = datetime.now()
            logger.info(f"[STEP 5] Cosine similarity computed in {(step5_time - step4_time).total_seconds():.2f}s")
            logger.info(f"Similarity matrix shape: {similarity_matrix.shape}")
            
            # Step 6: Store similarities in database
            logger.info("[STEP 6] Preparing to store similarities in database...")
            items = item_user_matrix.index.tolist()
            similarities_count = 0
            
            logger.info(f"Processing {len(items)} items for threshold {threshold}")
            
            # Count similarities above threshold first
            logger.info("[STEP 6.1] Counting similarities above threshold...")
            above_threshold_count = 0
            for i in range(len(items)):
                for j in range(len(items)):
                    if i != j and similarity_matrix[i][j] > threshold:
                        above_threshold_count += 1
            
            logger.info(f"Found {above_threshold_count} similarities above threshold {threshold}")
            
            step6_prep_time = datetime.now()
            logger.info(f"[STEP 6.1] Threshold filtering completed in {(step6_prep_time - step5_time).total_seconds():.2f}s")
            
            logger.info("[STEP 6.2] Clearing existing similarities...")
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Clear existing similarities
                    await cur.execute("DELETE FROM item_similarity")
                    
            step6_clear_time = datetime.now()
            logger.info(f"[STEP 6.2] Existing similarities cleared in {(step6_clear_time - step6_prep_time).total_seconds():.2f}s")
            
            logger.info("[STEP 6.3] Inserting new similarities with batch processing...")
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Batch insert for much better performance
                    batch_size = 100
                    batch_data = []
                    insert_count = 0
                    
                    for i, item1 in enumerate(items):
                        if i % 50 == 0 and i > 0:  # Log progress every 50 items
                            logger.info(f"Processing item {i}/{len(items)}, prepared {len(batch_data)} for batch, inserted {insert_count} total")
                        
                        for j, item2 in enumerate(items):
                            if i != j and similarity_matrix[i][j] > threshold:
                                batch_data.append((item1, item2, float(similarity_matrix[i][j])))
                                
                                # Execute batch when it reaches batch_size
                                if len(batch_data) >= batch_size:
                                    await cur.executemany("""
                                        INSERT INTO item_similarity (isbn13_1, isbn13_2, similarity)
                                        VALUES (%s, %s, %s)
                                        ON CONFLICT (isbn13_1, isbn13_2) 
                                        DO UPDATE SET similarity = EXCLUDED.similarity
                                    """, batch_data)
                                    
                                    insert_count += len(batch_data)
                                    batch_data = []
                                    
                                    # Log progress every 10k inserts
                                    if insert_count % 10000 == 0:
                                        logger.info(f"Batch inserted {insert_count} similarities so far...")
                    
                    # Insert remaining batch
                    if batch_data:
                        await cur.executemany("""
                            INSERT INTO item_similarity (isbn13_1, isbn13_2, similarity)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (isbn13_1, isbn13_2) 
                            DO UPDATE SET similarity = EXCLUDED.similarity
                        """, batch_data)
                        insert_count += len(batch_data)
                    
                    similarities_count = insert_count
                    await conn.commit()
                    logger.info(f"Batch insert completed! Total inserted: {insert_count}")
                    
            step6_insert_time = datetime.now()
            logger.info(f"[STEP 6.3] Inserted {similarities_count} similarities in {(step6_insert_time - step6_clear_time).total_seconds():.2f}s")
                    
            logger.info("[STEP 7] Updating computation metadata...")
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Update computation timestamp
                    await cur.execute("""
                        INSERT INTO similarity_metadata (type, last_computed, total_pairs)
                        VALUES ('item', %s, %s)
                        ON CONFLICT (type) DO UPDATE SET 
                        last_computed = EXCLUDED.last_computed,
                        total_pairs = EXCLUDED.total_pairs
                    """, (datetime.now(), similarities_count))
                    await conn.commit()
            
            final_time = datetime.now()
            total_duration = (final_time - start_time).total_seconds()
            
            logger.info(f"[COMPLETED] Item similarity computation finished in {total_duration:.2f}s")
            logger.info(f"Computed {similarities_count} item similarities from {len(items)} books")
            
            return {
                "status": "success",
                "total_books": len(items),
                "similarities_computed": similarities_count,
                "threshold_used": threshold,
                "computation_time": datetime.now().isoformat(),
                "duration_seconds": total_duration
            }
            
        except Exception as e:
            logger.error(f"Error computing item similarity: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    async def compute_user_similarity(self, threshold: float = 0.1) -> Dict[str, Any]:
        """
        Compute user-user similarity based on rating patterns using cosine similarity.
        
        Args:
            threshold: Minimum similarity score to store
            
        Returns:
            Dictionary with computation statistics
        """
        start_time = datetime.now()
        logger.info(f"[USER-STEP 1] Starting user similarity computation at {start_time}")
        
        try:
            # Load ratings with timing
            logger.info("[USER-STEP 1.1] Loading ratings from database...")
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get all ratings
                    ratings_query = """
                        SELECT user_id, isbn13, rating 
                        FROM ratings 
                        WHERE rating IS NOT NULL
                        ORDER BY user_id, isbn13
                    """
                    await cur.execute(ratings_query)
                    ratings = await cur.fetchall()
                    
            step1_time = datetime.now()
            logger.info(f"[USER-STEP 1.2] Loaded {len(ratings)} ratings in {(step1_time - start_time).total_seconds():.2f}s")
                    
            if len(ratings) < 2:
                return {"status": "error", "message": "Insufficient rating data"}
            
            # Convert to DataFrame and create user-item matrix
            logger.info("[USER-STEP 2] Converting to DataFrame...")
            df = pd.DataFrame(ratings)
            step2_time = datetime.now()
            logger.info(f"[USER-STEP 2] DataFrame created in {(step2_time - step1_time).total_seconds():.2f}s")
            
            unique_users = df['user_id'].nunique()
            unique_books = df['isbn13'].nunique()
            logger.info(f"Unique users: {unique_users}, Unique books: {unique_books}")
            
            # Create pivot table (user-item matrix)
            logger.info("[USER-STEP 3] Creating user-item pivot table...")
            user_item_matrix = df.pivot_table(
                index='user_id', 
                columns='isbn13', 
                values='rating', 
                fill_value=0
            )
            step3_time = datetime.now()
            logger.info(f"[USER-STEP 3] Pivot table created in {(step3_time - step2_time).total_seconds():.2f}s")
            logger.info(f"User-item matrix shape: {user_item_matrix.shape}")
            
            # Compute cosine similarity between users
            logger.info("[USER-STEP 4] Computing user cosine similarity matrix...")
            matrix_size_mb = (user_item_matrix.shape[0] ** 2 * 8) / 1024 / 1024
            logger.info(f"Expected similarity matrix size: {matrix_size_mb:.2f} MB")
            
            similarity_matrix = cosine_similarity(user_item_matrix.values)
            step4_time = datetime.now()
            logger.info(f"[USER-STEP 4] User similarity computed in {(step4_time - step3_time).total_seconds():.2f}s")
            
            # Store similarities in database with batch processing
            logger.info("[USER-STEP 5] Preparing user similarity database storage...")
            users = user_item_matrix.index.tolist()
            similarities_count = 0
            
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Clear existing similarities
                    await cur.execute("DELETE FROM user_similarity")
                    
                    logger.info("[USER-STEP 5.1] Inserting user similarities with batch processing...")
                    # Batch insert for performance
                    batch_size = 100
                    batch_data = []
                    insert_count = 0
                    
                    for i, user1 in enumerate(users):
                        for j, user2 in enumerate(users):
                            if i != j and similarity_matrix[i][j] > threshold:
                                batch_data.append((str(user1), str(user2), float(similarity_matrix[i][j])))
                                
                                # Execute batch when full
                                if len(batch_data) >= batch_size:
                                    await cur.executemany("""
                                        INSERT INTO user_similarity (user_id_1, user_id_2, similarity)
                                        VALUES (%s, %s, %s)
                                        ON CONFLICT (user_id_1, user_id_2) 
                                        DO UPDATE SET similarity = EXCLUDED.similarity
                                    """, batch_data)
                                    
                                    insert_count += len(batch_data)
                                    batch_data = []
                                    
                                    if insert_count % 5000 == 0:
                                        logger.info(f"User batch inserted {insert_count} similarities so far...")
                    
                    # Insert remaining
                    if batch_data:
                        await cur.executemany("""
                            INSERT INTO user_similarity (user_id_1, user_id_2, similarity)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (user_id_1, user_id_2) 
                            DO UPDATE SET similarity = EXCLUDED.similarity
                        """, batch_data)
                        insert_count += len(batch_data)
                    
                    similarities_count = insert_count
                    await conn.commit()
                    logger.info(f"User batch insert completed! Total inserted: {insert_count}")
                    
            final_time = datetime.now()
            total_duration = (final_time - start_time).total_seconds()
            
            logger.info(f"[USER-COMPLETED] User similarity computation finished in {total_duration:.2f}s")
            logger.info(f"Computed {similarities_count} user similarities from {len(users)} users")
            
            return {
                "status": "success",
                "total_users": len(users),
                "similarities_computed": similarities_count,
                "threshold_used": threshold,
                "computation_time": datetime.now().isoformat(),
                "duration_seconds": total_duration
            }
            
        except Exception as e:
            logger.error(f"Error computing user similarity: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    async def get_similarity_status(self) -> Dict[str, Any]:
        """
        Get the status of similarity computations.
        
        Returns:
            Dictionary with similarity computation status and statistics
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get metadata about last computations
                    await cur.execute("""
                        SELECT type, last_computed, total_pairs
                        FROM similarity_metadata
                        ORDER BY type
                    """)
                    metadata = await cur.fetchall()
                    
                    # Get current counts
                    await cur.execute("SELECT COUNT(*) as count FROM item_similarity")
                    item_count = (await cur.fetchone())['count']
                    
                    await cur.execute("SELECT COUNT(*) as count FROM user_similarity")
                    user_count = (await cur.fetchone())['count']
                    
                    # Get total ratings count
                    await cur.execute("SELECT COUNT(*) as count FROM ratings")
                    ratings_count = (await cur.fetchone())['count']
                    
                    # Check if similarities are outdated (more than 24 hours)
                    status = {}
                    for meta in metadata:
                        hours_since_update = (datetime.now() - meta['last_computed']).total_seconds() / 3600
                        status[meta['type']] = {
                            "last_computed": meta['last_computed'].isoformat(),
                            "total_pairs": meta['total_pairs'],
                            "hours_since_update": round(hours_since_update, 2),
                            "needs_update": hours_since_update > 24
                        }
                    
                    return {
                        "status": "success",
                        "current_counts": {
                            "item_similarities": item_count,
                            "user_similarities": user_count,
                            "total_ratings": ratings_count
                        },
                        "computation_status": status
                    }
                    
        except Exception as e:
            logger.error(f"Error getting similarity status: {str(e)}")
            return {"status": "error", "message": str(e)}
    
    async def compute_all_similarities(self, item_threshold: float = 0.1, user_threshold: float = 0.1) -> Dict[str, Any]:
        """
        Compute both item and user similarities.
        
        Args:
            item_threshold: Minimum similarity score for items
            user_threshold: Minimum similarity score for users
            
        Returns:
            Combined results from both computations
        """
        logger.info("Starting comprehensive similarity computation...")
        
        item_result = await self.compute_item_similarity(item_threshold)
        user_result = await self.compute_user_similarity(user_threshold)
        
        return {
            "status": "completed",
            "item_computation": item_result,
            "user_computation": user_result,
            "total_computation_time": datetime.now().isoformat()
        }

# Factory function for dependency injection
_collaborative_service = None

def get_collaborative_service() -> CollaborativeFilteringService:
    """Get or create a CollaborativeFilteringService instance."""
    global _collaborative_service
    if _collaborative_service is None:
        _collaborative_service = CollaborativeFilteringService()
    return _collaborative_service