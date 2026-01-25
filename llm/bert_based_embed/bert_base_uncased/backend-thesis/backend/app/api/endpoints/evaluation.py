from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
from pydantic import BaseModel, Field

from app.services.evaluate import get_evaluation_service

router = APIRouter()


class TrainTestSplitRequest(BaseModel):
    """Request model for train/test split."""
    test_ratio: float = Field(default=0.2, ge=0.1, le=0.5, description="Ratio of test data (0.1-0.5)")
    min_interactions: int = Field(default=1, ge=1, description="Minimum interactions per user")
    random_seed: int = Field(default=42, description="Random seed for reproducibility")


class EvaluateRequest(BaseModel):
    """Request model for evaluation."""
    k: int = Field(default=10, ge=1, le=100, description="Number of recommendations (Top-K)")
    max_users: Optional[int] = Field(default=None, ge=1, description="Maximum users to evaluate (None = all)")


class EvaluateAllRequest(BaseModel):
    """Request model for comprehensive evaluation."""
    k_values: List[int] = Field(default=[5, 10, 20], description="List of K values to evaluate")
    max_users: Optional[int] = Field(default=None, ge=1, description="Maximum users to evaluate")


@router.post("/split-train-test")
async def split_train_test_data(request: TrainTestSplitRequest):
    """
    Split user ratings into train and test sets for evaluation.
    
    This endpoint creates an evaluation_split table with chronologically split data:
    - Earlier interactions → training set
    - Later interactions → test set (ground truth)
    
    Only users with >= min_interactions are included.
    """
    evaluation_service = get_evaluation_service()
    
    result = await evaluation_service.split_train_test(
        test_ratio=request.test_ratio,
        min_interactions=request.min_interactions,
        random_seed=request.random_seed
    )
    
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    return result


@router.post("/evaluate/item-cf")
async def evaluate_item_based_cf(request: EvaluateRequest):
    """
    Evaluate Item-based Collaborative Filtering.
    
    Computes Precision@K, Recall@K, and F1@K by:
    1. For each user, get their training items
    2. For each training item, find similar items using item_similarity table
    3. Aggregate candidates and rank them
    4. Compare Top-K recommendations against test set (ground truth)
    
    Requires train/test split to be created first.
    """
    evaluation_service = get_evaluation_service()
    
    result = await evaluation_service.evaluate_item_based_cf(
        k=request.k,
        max_users=request.max_users
    )
    
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    return result


@router.post("/evaluate/user-cf")
async def evaluate_user_based_cf(request: EvaluateRequest):
    """
    Evaluate User-based Collaborative Filtering.
    
    Computes Precision@K, Recall@K, and F1@K by:
    1. For each user, find similar users using user_similarity table
    2. Collect items rated by similar users
    3. Score items using weighted sum of ratings
    4. Compare Top-K recommendations against test set (ground truth)
    
    Requires train/test split to be created first.
    """
    evaluation_service = get_evaluation_service()
    
    result = await evaluation_service.evaluate_user_based_cf(
        k=request.k,
        max_users=request.max_users
    )
    
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    return result


@router.post("/evaluate/content-cf")
async def evaluate_content_based_cf(request: EvaluateRequest):
    """
    Evaluate Content-based Filtering (Semantic/Embedding-based).
    
    Computes Precision@K, Recall@K, and F1@K by:
    1. For each user, get their training items with embeddings
    2. Calculate average embedding vector
    3. Find similar books using cosine similarity on embeddings
    4. Compare Top-K recommendations against test set (ground truth)
    
    Requires:
    - train/test split to be created first
    - book_embeddings table with vector embeddings
    """
    evaluation_service = get_evaluation_service()
    
    result = await evaluation_service.evaluate_content_based_cf(
        k=request.k,
        max_users=request.max_users
    )
    
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    return result


@router.post("/evaluate/all")
async def evaluate_all_algorithms(request: EvaluateAllRequest):
    """
    Comprehensive evaluation of Item-CF and User-CF for multiple K values.
    
    Evaluates both collaborative filtering algorithms for each K value in k_values list:
    - Item-based Collaborative Filtering
    - User-based Collaborative Filtering
    
    Useful for comparing performance across different K values.
    
    Example response shows metrics for both algorithms at K=5, 10, 20.
    """
    evaluation_service = get_evaluation_service()
    
    result = await evaluation_service.evaluate_all(
        k_values=request.k_values,
        max_users=request.max_users
    )
    
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
    
    return result


@router.get("/split-status")
async def get_split_status():
    """
    Get status of train/test split.
    
    Returns information about the current evaluation split including:
    - Number of users in train/test sets
    - Total interactions per split
    - Split creation timestamp
    """
    evaluation_service = get_evaluation_service()
    
    try:
        from app.core.database import get_db_connection
        
        async with get_db_connection() as conn:
            async with conn.cursor() as cur:
                # Check if split table exists
                await cur.execute("""
                    SELECT COUNT(*) as count
                    FROM information_schema.tables
                    WHERE table_name = 'evaluation_split'
                """)
                table_exists = (await cur.fetchone())['count'] > 0
                
                if not table_exists:
                    return {
                        "status": "not_created",
                        "message": "Train/test split has not been created yet. Use /split-train-test endpoint."
                    }
                
                # Get split statistics
                await cur.execute("""
                    SELECT 
                        split,
                        COUNT(DISTINCT user_id) as num_users,
                        COUNT(*) as num_interactions
                    FROM evaluation_split
                    GROUP BY split
                """)
                split_stats = await cur.fetchall()
                
                await cur.execute("""
                    SELECT MAX(created_at) as last_created
                    FROM evaluation_split
                """)
                last_created = (await cur.fetchone())['last_created']
                
                stats = {row['split']: row for row in split_stats}
                
                return {
                    "status": "created",
                    "train": {
                        "num_users": stats.get('train', {}).get('num_users', 0),
                        "num_interactions": stats.get('train', {}).get('num_interactions', 0)
                    },
                    "test": {
                        "num_users": stats.get('test', {}).get('num_users', 0),
                        "num_interactions": stats.get('test', {}).get('num_interactions', 0)
                    },
                    "last_created": last_created.isoformat() if last_created else None
                }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
