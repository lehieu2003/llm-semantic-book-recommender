import logging
from typing import List, Dict, Any, Set, Tuple
from datetime import datetime
import asyncio
from collections import defaultdict
import random
import numpy as np
import ast

from app.core.database import get_db_connection

logger = logging.getLogger(__name__)


class EvaluationService:
    """
    Service for evaluating collaborative filtering recommendation algorithms.
    Supports evaluation of item-based and user-based collaborative filtering.
    """

    def __init__(self):
        """Initialize the evaluation service."""
        pass

    async def split_train_test(
        self,
        test_ratio: float = 0.2,
        min_interactions: int = 1,
        random_seed: int = 42
    ) -> Dict[str, Any]:
        """
        Split user ratings into train and test sets.
        
        Args:
            test_ratio: Ratio of test data (default 0.2 = 20%)
            min_interactions: Minimum number of interactions per user to include
            random_seed: Random seed for reproducibility
            
        Returns:
            Dictionary with train/test statistics
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get all ratings
                    await cur.execute("""
                        SELECT user_id, isbn13, rating, created_at
                        FROM ratings
                        ORDER BY created_at
                    """)
                    all_ratings = await cur.fetchall()

            if not all_ratings:
                return {"status": "error", "message": "No ratings found"}

            # Group ratings by user
            user_ratings = defaultdict(list)
            for rating in all_ratings:
                user_ratings[rating['user_id']].append({
                    'isbn13': rating['isbn13'],
                    'rating': rating['rating'],
                    'created_at': rating['created_at']
                })

            # Filter users with sufficient interactions
            eligible_users = {
                user_id: ratings 
                for user_id, ratings in user_ratings.items() 
                if len(ratings) >= min_interactions
            }

            logger.info(f"Found {len(eligible_users)} users with >= {min_interactions} interactions")

            # Split each user's ratings
            random.seed(random_seed)
            train_data = []
            test_data = []

            for user_id, ratings in eligible_users.items():
                # Sort by timestamp to ensure chronological split
                sorted_ratings = sorted(ratings, key=lambda x: x['created_at'])
                
                # Deduplicate by ISBN (keep latest rating if user rated same book multiple times)
                seen_isbns = set()
                unique_ratings = []
                for rating in reversed(sorted_ratings):  # Start from latest
                    if rating['isbn13'] not in seen_isbns:
                        unique_ratings.append(rating)
                        seen_isbns.add(rating['isbn13'])
                unique_ratings.reverse()  # Back to chronological order
                
                n_test = max(1, int(len(unique_ratings) * test_ratio))
                n_train = len(unique_ratings) - n_test

                # Use later interactions as test set
                train_ratings = unique_ratings[:n_train]
                test_ratings = unique_ratings[n_train:]

                for rating in train_ratings:
                    train_data.append({
                        'user_id': user_id,
                        'isbn13': rating['isbn13'],
                        'rating': rating['rating'],
                        'split': 'train'
                    })

                for rating in test_ratings:
                    test_data.append({
                        'user_id': user_id,
                        'isbn13': rating['isbn13'],
                        'rating': rating['rating'],
                        'split': 'test'
                    })

            # Store split information in database
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Create evaluation_split table if not exists
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS evaluation_split (
                            user_id VARCHAR(255) NOT NULL,
                            isbn13 VARCHAR(13) NOT NULL,
                            rating FLOAT NOT NULL,
                            split VARCHAR(10) NOT NULL,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                            PRIMARY KEY (user_id, isbn13, split)
                        )
                    """)

                    # Clear existing split
                    await cur.execute("TRUNCATE TABLE evaluation_split")

                    # Batch insert for better performance
                    all_data = train_data + test_data
                    
                    if all_data:
                        # Use executemany for batch insert
                        insert_query = """
                            INSERT INTO evaluation_split (user_id, isbn13, rating, split)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT (user_id, isbn13, split) DO UPDATE 
                            SET rating = EXCLUDED.rating
                        """
                        
                        values = [
                            (item['user_id'], item['isbn13'], item['rating'], item['split'])
                            for item in all_data
                        ]
                        
                        await cur.executemany(insert_query, values)

                    await conn.commit()

            return {
                "status": "success",
                "total_users": len(eligible_users),
                "train_size": len(train_data),
                "test_size": len(test_data),
                "test_ratio": test_ratio,
                "min_interactions": min_interactions,
                "created_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error splitting train/test data: {str(e)}")
            return {"status": "error", "message": str(e)}

    async def get_item_based_recommendations_for_eval(
        self,
        user_id: str,
        k: int = 10,
        seed_limit: int = 5
    ) -> List[str]:
        """
        Generate item-based recommendations for a user using only training data.
        
        Args:
            user_id: User ID
            k: Number of recommendations to return
            seed_limit: Number of similar items to consider per seed item
            
        Returns:
            List of recommended ISBN13s
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get user's training items
                    await cur.execute("""
                        SELECT isbn13, rating
                        FROM evaluation_split
                        WHERE user_id = %s AND split = 'train'
                        ORDER BY rating DESC, created_at DESC
                    """, (str(user_id),))
                    train_items = await cur.fetchall()

            if not train_items:
                return []

            # Collect candidates from similar items
            candidate_scores = defaultdict(float)
            train_isbn_set = {item['isbn13'] for item in train_items}

            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    for seed_item in train_items:
                        seed_isbn = seed_item['isbn13']
                        
                        # Get similar items
                        await cur.execute("""
                            SELECT 
                                s.isbn13_2 as isbn13,
                                s.similarity,
                                COUNT(DISTINCT f.user_id) as num_favorites,
                                COALESCE(AVG(r.rating), 0) as avg_rating
                            FROM item_similarity s
                            INNER JOIN books b ON s.isbn13_2 = b.isbn13
                            LEFT JOIN favorites f ON s.isbn13_2 = f.isbn13
                            LEFT JOIN ratings r ON s.isbn13_2 = r.isbn13
                            WHERE s.isbn13_1 = %s
                            GROUP BY s.isbn13_2, s.similarity
                            ORDER BY s.similarity DESC, num_favorites DESC, avg_rating DESC
                            LIMIT %s
                        """, (seed_isbn, seed_limit))
                        
                        similar_items = await cur.fetchall()
                        
                        # Aggregate scores (using max similarity)
                        for item in similar_items:
                            candidate_isbn = item['isbn13']
                            if candidate_isbn not in train_isbn_set:
                                # Use max similarity as score
                                candidate_scores[candidate_isbn] = max(
                                    candidate_scores[candidate_isbn],
                                    float(item['similarity'])
                                )

            # Sort by score and return top-K
            sorted_candidates = sorted(
                candidate_scores.items(),
                key=lambda x: x[1],
                reverse=True
            )

            return [isbn for isbn, score in sorted_candidates[:k]]

        except Exception as e:
            logger.error(f"Error generating item-based recommendations for user {user_id}: {str(e)}")
            return []

    async def get_user_based_recommendations_for_eval(
        self,
        user_id: str,
        k: int = 10,
        similar_users_limit: int = 20
    ) -> List[str]:
        """
        Generate user-based recommendations for a user using only training data.
        
        Args:
            user_id: User ID
            k: Number of recommendations to return
            similar_users_limit: Number of similar users to consider
            
        Returns:
            List of recommended ISBN13s
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get user's training items
                    await cur.execute("""
                        SELECT isbn13
                        FROM evaluation_split
                        WHERE user_id = %s AND split = 'train'
                    """, (str(user_id),))
                    train_items = await cur.fetchall()

            train_isbn_set = {item['isbn13'] for item in train_items}

            # Get similar users
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("""
                        SELECT user_id_2 as similar_user_id, similarity
                        FROM user_similarity
                        WHERE user_id_1 = %s
                        ORDER BY similarity DESC
                        LIMIT %s
                    """, (str(user_id), similar_users_limit))
                    similar_users = await cur.fetchall()

            if not similar_users:
                return []

            # Collect candidates from similar users
            candidate_scores = defaultdict(float)
            total_similarity = sum(float(u['similarity']) for u in similar_users)

            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    for similar_user in similar_users:
                        similar_user_id = similar_user['similar_user_id']
                        similarity = float(similar_user['similarity'])
                        
                        # Get items rated by similar user (from train split)
                        await cur.execute("""
                            SELECT isbn13, rating
                            FROM evaluation_split
                            WHERE user_id = %s AND split = 'train'
                        """, (str(similar_user_id),))
                        
                        similar_user_items = await cur.fetchall()
                        
                        # Weighted scoring
                        for item in similar_user_items:
                            candidate_isbn = item['isbn13']
                            if candidate_isbn not in train_isbn_set:
                                # Weighted sum of ratings
                                candidate_scores[candidate_isbn] += similarity * float(item['rating'])

            # Normalize scores
            if total_similarity > 0:
                for isbn in candidate_scores:
                    candidate_scores[isbn] /= total_similarity

            # Sort by score and return top-K
            sorted_candidates = sorted(
                candidate_scores.items(),
                key=lambda x: x[1],
                reverse=True
            )

            return [isbn for isbn, score in sorted_candidates[:k]]

        except Exception as e:
            logger.error(f"Error generating user-based recommendations for user {user_id}: {str(e)}")
            return []

    async def get_content_based_recommendations_for_eval(
        self,
        user_id: str,
        k: int = 10,
        train_cutoff_date: datetime = None
    ) -> List[str]:
        """
        Generate content-based recommendations for a user using only training data from favorites.
        
        Args:
            user_id: User ID
            k: Number of recommendations to return
            train_cutoff_date: Date to split train/test (favorites before this date = train)
            
        Returns:
            List of recommended ISBN13s
        """
        try:
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get user's favorite books with embeddings (train data)
                    if train_cutoff_date:
                        await cur.execute("""
                            SELECT be.isbn13, be.embedding
                            FROM favorites f
                            JOIN book_embeddings be ON f.isbn13 = be.isbn13
                            WHERE f.user_id = %s AND f.created_at < %s
                            ORDER BY f.created_at
                        """, (str(user_id), train_cutoff_date))
                    else:
                        await cur.execute("""
                            SELECT be.isbn13, be.embedding
                            FROM favorites f
                            JOIN book_embeddings be ON f.isbn13 = be.isbn13
                            WHERE f.user_id = %s
                            ORDER BY f.created_at
                        """, (str(user_id),))
                    
                    train_books = await cur.fetchall()

            if not train_books:
                logger.warning(f"No training favorites with embeddings for user {user_id}")
                return []

            # Calculate average embedding
            embeddings = []
            for book in train_books:
                emb = book['embedding']
                if emb is None:
                    continue
                if isinstance(emb, str):
                    try:
                        emb = ast.literal_eval(emb)
                    except Exception:
                        continue
                embeddings.append([float(x) for x in emb])

            if not embeddings:
                logger.warning(f"No valid embeddings for user {user_id}")
                return []

            embeddings_array = np.array(embeddings, dtype=float)
            avg_embedding = np.mean(embeddings_array, axis=0).tolist()

            # Get train ISBN set to exclude
            train_isbn_set = {book['isbn13'] for book in train_books}

            # Find similar books using vector similarity
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("""
                        SELECT 
                            be.isbn13,
                            1 - (be.embedding <=> %s::vector) AS similarity
                        FROM book_embeddings be
                        WHERE be.isbn13 != ALL(%s::varchar[])
                        ORDER BY be.embedding <=> %s::vector
                        LIMIT %s
                    """, (avg_embedding, list(train_isbn_set), avg_embedding, k))
                    recommendations = await cur.fetchall()

            return [rec['isbn13'] for rec in recommendations]

        except Exception as e:
            logger.error(f"Error generating content-based recommendations for user {user_id}: {str(e)}")
            return []

    def calculate_metrics(
        self,
        recommended: List[str],
        relevant: List[str],
        k: int
    ) -> Dict[str, float]:
        """
        Calculate Precision@K, Recall@K, and F1@K.
        
        Args:
            recommended: List of recommended items (top-K)
            relevant: List of relevant items (ground truth)
            k: K value for metrics
            
        Returns:
            Dictionary with precision, recall, and f1 scores
        """
        recommended_set = set(recommended[:k])
        relevant_set = set(relevant)
        
        # Calculate intersection
        hits = len(recommended_set & relevant_set)
        
        # Precision@K
        precision = hits / k if k > 0 else 0.0
        
        # Recall@K
        recall = hits / len(relevant_set) if len(relevant_set) > 0 else 0.0
        
        # F1@K
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        
        return {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "hits": hits,
            "recommended_count": len(recommended_set),
            "relevant_count": len(relevant_set)
        }

    async def evaluate_item_based_cf(
        self,
        k: int = 10,
        max_users: int = None
    ) -> Dict[str, Any]:
        """
        Evaluate item-based collaborative filtering.
        
        Args:
            k: Number of recommendations (Top-K)
            max_users: Maximum number of users to evaluate (None = all)
            
        Returns:
            Evaluation results with average metrics
        """
        start_time = datetime.now()
        logger.info(f"Starting Item-CF evaluation with K={k}")

        try:
            # Get all users from test split
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("""
                        SELECT DISTINCT user_id
                        FROM evaluation_split
                        WHERE split = 'test'
                        LIMIT %s
                    """, (max_users,) if max_users else (999999,))
                    users = await cur.fetchall()

            if not users:
                return {"status": "error", "message": "No test users found. Please run train/test split first."}

            user_ids = [u['user_id'] for u in users]
            logger.info(f"Evaluating {len(user_ids)} users")

            # Evaluate each user
            all_metrics = []
            
            for idx, user_id in enumerate(user_ids):
                if (idx + 1) % 10 == 0:
                    logger.info(f"Processing user {idx + 1}/{len(user_ids)}")

                # Get test items (ground truth)
                async with get_db_connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute("""
                            SELECT isbn13
                            FROM evaluation_split
                            WHERE user_id = %s AND split = 'test'
                        """, (str(user_id),))
                        test_items = await cur.fetchall()

                relevant = [item['isbn13'] for item in test_items]

                if not relevant:
                    continue

                # Generate recommendations
                recommended = await self.get_item_based_recommendations_for_eval(str(user_id), k=k)

                if not recommended:
                    continue

                # Calculate metrics
                metrics = self.calculate_metrics(recommended, relevant, k)
                all_metrics.append(metrics)

            # Calculate average metrics
            if not all_metrics:
                return {
                    "status": "error",
                    "message": "No valid evaluations could be performed"
                }

            avg_precision = sum(m['precision'] for m in all_metrics) / len(all_metrics)
            avg_recall = sum(m['recall'] for m in all_metrics) / len(all_metrics)
            avg_f1 = sum(m['f1'] for m in all_metrics) / len(all_metrics)

            duration = (datetime.now() - start_time).total_seconds()

            logger.info(f"Item-CF Evaluation completed in {duration:.2f}s")
            logger.info(f"Precision@{k}: {avg_precision:.4f}")
            logger.info(f"Recall@{k}: {avg_recall:.4f}")
            logger.info(f"F1@{k}: {avg_f1:.4f}")

            return {
                "status": "success",
                "algorithm": "item_based_cf",
                "k": k,
                "users_evaluated": len(all_metrics),
                "metrics": {
                    f"precision_at_{k}": round(avg_precision, 4),
                    f"recall_at_{k}": round(avg_recall, 4),
                    f"f1_at_{k}": round(avg_f1, 4)
                },
                "duration_seconds": round(duration, 2),
                "evaluated_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error evaluating item-based CF: {str(e)}")
            return {"status": "error", "message": str(e)}

    async def evaluate_user_based_cf(
        self,
        k: int = 10,
        max_users: int = None
    ) -> Dict[str, Any]:
        """
        Evaluate user-based collaborative filtering.
        
        Args:
            k: Number of recommendations (Top-K)
            max_users: Maximum number of users to evaluate (None = all)
            
        Returns:
            Evaluation results with average metrics
        """
        start_time = datetime.now()
        logger.info(f"Starting User-CF evaluation with K={k}")

        try:
            # Get all users from test split
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("""
                        SELECT DISTINCT user_id
                        FROM evaluation_split
                        WHERE split = 'test'
                        LIMIT %s
                    """, (max_users,) if max_users else (999999,))
                    users = await cur.fetchall()

            if not users:
                return {"status": "error", "message": "No test users found. Please run train/test split first."}

            user_ids = [u['user_id'] for u in users]
            logger.info(f"Evaluating {len(user_ids)} users")

            # Evaluate each user
            all_metrics = []
            
            for idx, user_id in enumerate(user_ids):
                if (idx + 1) % 10 == 0:
                    logger.info(f"Processing user {idx + 1}/{len(user_ids)}")

                # Get test items (ground truth)
                async with get_db_connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute("""
                            SELECT isbn13
                            FROM evaluation_split
                            WHERE user_id = %s AND split = 'test'
                        """, (str(user_id),))
                        test_items = await cur.fetchall()

                relevant = [item['isbn13'] for item in test_items]

                if not relevant:
                    continue

                # Generate recommendations
                recommended = await self.get_user_based_recommendations_for_eval(str(user_id), k=k)

                if not recommended:
                    continue

                # Calculate metrics
                metrics = self.calculate_metrics(recommended, relevant, k)
                all_metrics.append(metrics)

            # Calculate average metrics
            if not all_metrics:
                return {
                    "status": "error",
                    "message": "No valid evaluations could be performed"
                }

            avg_precision = sum(m['precision'] for m in all_metrics) / len(all_metrics)
            avg_recall = sum(m['recall'] for m in all_metrics) / len(all_metrics)
            avg_f1 = sum(m['f1'] for m in all_metrics) / len(all_metrics)

            duration = (datetime.now() - start_time).total_seconds()

            logger.info(f"User-CF Evaluation completed in {duration:.2f}s")
            logger.info(f"Precision@{k}: {avg_precision:.4f}")
            logger.info(f"Recall@{k}: {avg_recall:.4f}")
            logger.info(f"F1@{k}: {avg_f1:.4f}")

            return {
                "status": "success",
                "algorithm": "user_based_cf",
                "k": k,
                "users_evaluated": len(all_metrics),
                "metrics": {
                    f"precision_at_{k}": round(avg_precision, 4),
                    f"recall_at_{k}": round(avg_recall, 4),
                    f"f1_at_{k}": round(avg_f1, 4)
                },
                "duration_seconds": round(duration, 2),
                "evaluated_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error evaluating user-based CF: {str(e)}")
            return {"status": "error", "message": str(e)}

    async def evaluate_content_based_cf(
        self,
        k: int = 10,
        max_users: int = None,
        test_ratio: float = 0.2,
        min_favorites: int = 5
    ) -> Dict[str, Any]:
        """
        Evaluate content-based filtering using favorites data (chronological split).
        
        Args:
            k: Number of recommendations (Top-K)
            max_users: Maximum number of users to evaluate (None = all)
            test_ratio: Ratio of recent favorites to use as test set
            min_favorites: Minimum favorites per user to include
            
        Returns:
            Evaluation results with average metrics
        """
        start_time = datetime.now()
        logger.info(f"Starting Content-Based evaluation with K={k}")

        try:
            # Get users with sufficient favorites
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("""
                        SELECT user_id, COUNT(*) as fav_count
                        FROM favorites
                        GROUP BY user_id
                        HAVING COUNT(*) >= %s
                        ORDER BY COUNT(*) DESC
                        LIMIT %s
                    """, (min_favorites, max_users) if max_users else (min_favorites, 999999))
                    users = await cur.fetchall()

            if not users:
                return {"status": "error", "message": "No users with sufficient favorites found."}

            user_ids = [u['user_id'] for u in users]
            logger.info(f"Evaluating {len(user_ids)} users with >= {min_favorites} favorites")

            # Evaluate each user
            all_metrics = []
            
            for idx, user_id in enumerate(user_ids):
                if (idx + 1) % 10 == 0:
                    logger.info(f"Processing user {idx + 1}/{len(user_ids)}")

                # Get user's favorites chronologically
                async with get_db_connection() as conn:
                    async with conn.cursor() as cur:
                        await cur.execute("""
                            SELECT isbn13, created_at
                            FROM favorites
                            WHERE user_id = %s
                            ORDER BY created_at
                        """, (str(user_id),))
                        favorites = await cur.fetchall()

                if not favorites or len(favorites) < min_favorites:
                    continue

                # Split chronologically
                n_test = max(1, int(len(favorites) * test_ratio))
                n_train = len(favorites) - n_test
                
                # Ensure at least 1 train item
                if n_train < 1:
                    logger.warning(
                        f"User {user_id} has insufficient favorites ({len(favorites)}) "
                        f"for train/test split (would result in 0 train items). Skipping."
                    )
                    continue
                
                train_favorites = favorites[:n_train]
                test_favorites = favorites[n_train:]
                
                # Get cutoff date (last train item's date)
                train_cutoff_date = train_favorites[-1]['created_at']
                
                # Test set = ground truth
                relevant = [fav['isbn13'] for fav in test_favorites]

                if not relevant:
                    continue

                # Generate recommendations using only train data
                recommended = await self.get_content_based_recommendations_for_eval(
                    str(user_id), 
                    k=k, 
                    train_cutoff_date=train_cutoff_date
                )

                if not recommended:
                    continue

                # Calculate metrics
                metrics = self.calculate_metrics(recommended, relevant, k)
                all_metrics.append(metrics)

            # Calculate average metrics
            if not all_metrics:
                return {
                    "status": "error",
                    "message": "No valid evaluations could be performed"
                }

            avg_precision = sum(m['precision'] for m in all_metrics) / len(all_metrics)
            avg_recall = sum(m['recall'] for m in all_metrics) / len(all_metrics)
            avg_f1 = sum(m['f1'] for m in all_metrics) / len(all_metrics)

            duration = (datetime.now() - start_time).total_seconds()

            logger.info(f"Content-Based Evaluation completed in {duration:.2f}s")
            logger.info(f"Precision@{k}: {avg_precision:.4f}")
            logger.info(f"Recall@{k}: {avg_recall:.4f}")
            logger.info(f"F1@{k}: {avg_f1:.4f}")

            return {
                "status": "success",
                "algorithm": "content_based_cf",
                "k": k,
                "users_evaluated": len(all_metrics),
                "test_ratio": test_ratio,
                "min_favorites": min_favorites,
                "metrics": {
                    f"precision_at_{k}": round(avg_precision, 4),
                    f"recall_at_{k}": round(avg_recall, 4),
                    f"f1_at_{k}": round(avg_f1, 4)
                },
                "duration_seconds": round(duration, 2),
                "evaluated_at": datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error evaluating content-based CF: {str(e)}")
            return {"status": "error", "message": str(e)}

    async def evaluate_all(
        self,
        k_values: List[int] = [5, 10, 20],
        max_users: int = None
    ) -> Dict[str, Any]:
        """
        Evaluate Item-CF and User-CF for multiple K values.
        
        Args:
            k_values: List of K values to evaluate
            max_users: Maximum number of users to evaluate
            
        Returns:
            Combined evaluation results
        """
        logger.info(f"Starting comprehensive evaluation for K={k_values}")
        
        results = {
            "item_based_cf": {},
            "user_based_cf": {}
        }

        for k in k_values:
            # Evaluate Item-CF
            item_result = await self.evaluate_item_based_cf(k=k, max_users=max_users)
            results["item_based_cf"][f"k_{k}"] = item_result

            # Evaluate User-CF
            user_result = await self.evaluate_user_based_cf(k=k, max_users=max_users)
            results["user_based_cf"][f"k_{k}"] = user_result

        return {
            "status": "success",
            "k_values": k_values,
            "results": results,
            "evaluated_at": datetime.now().isoformat()
        }


# Singleton instance
_evaluation_service = None


def get_evaluation_service() -> EvaluationService:
    """Get or create an EvaluationService instance."""
    global _evaluation_service
    if _evaluation_service is None:
        _evaluation_service = EvaluationService()
    return _evaluation_service
