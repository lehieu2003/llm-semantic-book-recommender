from fastapi import APIRouter, Depends, Query, HTTPException, BackgroundTasks
from typing import Optional, Dict, Any
from app.services.collaborative_service import CollaborativeFilteringService, get_collaborative_service
from app.services.similarity_scheduler import SimilaritySchedulerService, get_scheduler_service
from app.api.dependencies import get_current_user
from app.schemas.user import User
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/compute/items")
async def compute_item_similarities(
    background_tasks: BackgroundTasks,
    threshold: float = Query(0.1, ge=0.01, le=0.9, description="Minimum similarity threshold to store"),
    run_in_background: bool = Query(True, description="Run computation in background"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Compute item-item similarities based on user ratings.
    This may take several minutes for large datasets.
    """
    await collaborative_service._ensure_metadata_table()
    
    if run_in_background:
        background_tasks.add_task(
            collaborative_service.compute_item_similarity, 
            threshold
        )
        return {
            "status": "started",
            "message": "Item similarity computation started in background",
            "threshold": threshold
        }
    else:
        result = await collaborative_service.compute_item_similarity(threshold)
        return result

@router.post("/compute/users")
async def compute_user_similarities(
    background_tasks: BackgroundTasks,
    threshold: float = Query(0.1, ge=0.01, le=0.9, description="Minimum similarity threshold to store"),
    run_in_background: bool = Query(True, description="Run computation in background"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Compute user-user similarities based on rating patterns.
    This may take several minutes for large datasets.
    """
    await collaborative_service._ensure_metadata_table()
    
    if run_in_background:
        background_tasks.add_task(
            collaborative_service.compute_user_similarity, 
            threshold
        )
        return {
            "status": "started",
            "message": "User similarity computation started in background",
            "threshold": threshold
        }
    else:
        result = await collaborative_service.compute_user_similarity(threshold)
        return result

@router.post("/compute/all")
async def compute_all_similarities(
    background_tasks: BackgroundTasks,
    item_threshold: float = Query(0.1, ge=0.01, le=0.9, description="Minimum similarity threshold for items"),
    user_threshold: float = Query(0.1, ge=0.01, le=0.9, description="Minimum similarity threshold for users"),
    run_in_background: bool = Query(True, description="Run computation in background"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Compute both item and user similarities.
    This is the recommended way to initialize the collaborative filtering system.
    """
    await collaborative_service._ensure_metadata_table()
    
    if run_in_background:
        background_tasks.add_task(
            collaborative_service.compute_all_similarities,
            item_threshold,
            user_threshold
        )
        return {
            "status": "started",
            "message": "All similarity computations started in background",
            "item_threshold": item_threshold,
            "user_threshold": user_threshold
        }
    else:
        result = await collaborative_service.compute_all_similarities(item_threshold, user_threshold)
        return result

@router.get("/status")
async def get_similarity_status(
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get the current status of similarity computations including last update times.
    """
    await collaborative_service._ensure_metadata_table()
    return await collaborative_service.get_similarity_status()

@router.delete("/clear")
async def clear_similarities(
    similarity_type: str = Query("all", regex="^(items|users|all)$", description="Type of similarities to clear"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Clear stored similarities. Use with caution as this will disable recommendations until recomputed.
    """
    try:
        from app.core.database import get_db_connection
        
        async with get_db_connection() as conn:
            async with conn.cursor() as cur:
                if similarity_type == "items":
                    await cur.execute("DELETE FROM item_similarity")
                    await cur.execute("DELETE FROM similarity_metadata WHERE type = 'item'")
                    message = "Item similarities cleared"
                elif similarity_type == "users":
                    await cur.execute("DELETE FROM user_similarity")
                    await cur.execute("DELETE FROM similarity_metadata WHERE type = 'user'")
                    message = "User similarities cleared"
                elif similarity_type == "all":
                    await cur.execute("DELETE FROM item_similarity")
                    await cur.execute("DELETE FROM user_similarity")
                    await cur.execute("DELETE FROM similarity_metadata")
                    message = "All similarities cleared"
                
                await conn.commit()
        
        logger.info(f"Similarities cleared: {similarity_type}")
        return {
            "status": "success",
            "message": message,
            "type_cleared": similarity_type
        }
        
    except Exception as e:
        logger.error(f"Error clearing similarities: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error clearing similarities: {str(e)}")

@router.get("/statistics")
async def get_similarity_statistics(
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get detailed statistics about similarities and recommendations performance.
    """
    try:
        from app.core.database import get_db_connection
        
        async with get_db_connection() as conn:
            async with conn.cursor() as cur:
                # Get similarity distribution statistics
                stats = {}
                
                # Item similarity stats
                await cur.execute("""
                    SELECT 
                        COUNT(*) as total_pairs,
                        AVG(similarity) as avg_similarity,
                        MIN(similarity) as min_similarity,
                        MAX(similarity) as max_similarity,
                        COUNT(DISTINCT isbn13_1) as unique_items
                    FROM item_similarity
                """)
                item_stats = await cur.fetchone()
                
                # User similarity stats
                await cur.execute("""
                    SELECT 
                        COUNT(*) as total_pairs,
                        AVG(similarity) as avg_similarity,
                        MIN(similarity) as min_similarity,
                        MAX(similarity) as max_similarity,
                        COUNT(DISTINCT user_id_1) as unique_users
                    FROM user_similarity
                """)
                user_stats = await cur.fetchone()
                
                # Rating coverage stats
                await cur.execute("""
                    SELECT 
                        COUNT(DISTINCT user_id) as total_users,
                        COUNT(DISTINCT isbn13) as total_books,
                        COUNT(*) as total_ratings,
                        AVG(rating) as avg_rating
                    FROM ratings
                """)
                rating_stats = await cur.fetchone()
                
                return {
                    "status": "success",
                    "item_similarities": {
                        "total_pairs": item_stats['total_pairs'] if item_stats else 0,
                        "average_similarity": float(item_stats['avg_similarity']) if item_stats and item_stats['avg_similarity'] else 0,
                        "min_similarity": float(item_stats['min_similarity']) if item_stats and item_stats['min_similarity'] else 0,
                        "max_similarity": float(item_stats['max_similarity']) if item_stats and item_stats['max_similarity'] else 0,
                        "unique_items": item_stats['unique_items'] if item_stats else 0
                    },
                    "user_similarities": {
                        "total_pairs": user_stats['total_pairs'] if user_stats else 0,
                        "average_similarity": float(user_stats['avg_similarity']) if user_stats and user_stats['avg_similarity'] else 0,
                        "min_similarity": float(user_stats['min_similarity']) if user_stats and user_stats['min_similarity'] else 0,
                        "max_similarity": float(user_stats['max_similarity']) if user_stats and user_stats['max_similarity'] else 0,
                        "unique_users": user_stats['unique_users'] if user_stats else 0
                    },
                    "dataset_coverage": {
                        "total_users": rating_stats['total_users'],
                        "total_books": rating_stats['total_books'],
                        "total_ratings": rating_stats['total_ratings'],
                        "average_rating": float(rating_stats['avg_rating']) if rating_stats['avg_rating'] else 0,
                        "sparsity": 1 - (rating_stats['total_ratings'] / (rating_stats['total_users'] * rating_stats['total_books'])) if rating_stats['total_users'] and rating_stats['total_books'] else 1
                    }
                }
                
    except Exception as e:
        logger.error(f"Error getting similarity statistics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting statistics: {str(e)}")

# Scheduler Management Endpoints
@router.post("/cancel-computation")
async def cancel_current_computation(
    current_user: User = Depends(get_current_user)
):
    """
    Emergency endpoint to cancel/restart server to stop stuck computations.
    This is a temporary solution - in production you'd want proper task cancellation.
    """
    import os
    import signal
    
    try:
        logger.warning("Emergency computation cancellation requested by user")
        # Send SIGTERM to current process to gracefully restart
        # Note: This is a simple approach - in production use proper task management
        os.kill(os.getpid(), signal.SIGTERM)
        return {
            "status": "success",
            "message": "Server restart initiated to cancel computation"
        }
    except Exception as e:
        logger.error(f"Error cancelling computation: {str(e)}")
        return {
            "status": "error", 
            "message": "Please restart server manually to cancel computation"
        }

@router.post("/scheduler/start")
async def start_scheduler(
    scheduler_service: SimilaritySchedulerService = Depends(get_scheduler_service),
    current_user: User = Depends(get_current_user)
):
    """
    Start the automatic similarity update scheduler.
    Scheduler will check for updates every hour and trigger recomputation when needed.
    """
    try:
        await scheduler_service.start_scheduler()
        return {
            "status": "success",
            "message": "Similarity scheduler started",
            "update_interval_hours": scheduler_service.update_interval_hours,
            "min_new_ratings_threshold": scheduler_service.min_new_ratings_threshold
        }
    except Exception as e:
        logger.error(f"Error starting scheduler: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error starting scheduler: {str(e)}")

@router.post("/scheduler/stop")
async def stop_scheduler(
    scheduler_service: SimilaritySchedulerService = Depends(get_scheduler_service),
    current_user: User = Depends(get_current_user)
):
    """Stop the automatic similarity update scheduler."""
    try:
        await scheduler_service.stop_scheduler()
        return {
            "status": "success", 
            "message": "Similarity scheduler stopped"
        }
    except Exception as e:
        logger.error(f"Error stopping scheduler: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error stopping scheduler: {str(e)}")

@router.post("/scheduler/force-update")
async def force_scheduler_update(
    background_tasks: BackgroundTasks,
    run_in_background: bool = Query(True, description="Run forced update in background"),
    scheduler_service: SimilaritySchedulerService = Depends(get_scheduler_service),
    current_user: User = Depends(get_current_user)
):
    """Force an immediate similarity update regardless of schedule."""
    try:
        if run_in_background:
            background_tasks.add_task(scheduler_service.force_update)
            return {
                "status": "started",
                "message": "Forced similarity update started in background"
            }
        else:
            await scheduler_service.force_update()
            return {
                "status": "completed",
                "message": "Forced similarity update completed"
            }
    except Exception as e:
        logger.error(f"Error forcing update: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error forcing update: {str(e)}")

@router.get("/scheduler/status")
async def get_scheduler_status(
    scheduler_service: SimilaritySchedulerService = Depends(get_scheduler_service),
    current_user: User = Depends(get_current_user)
):
    """Get the current status of the similarity scheduler."""
    return {
        "status": "success",
        "scheduler_running": scheduler_service.is_running,
        "update_interval_hours": scheduler_service.update_interval_hours,
        "min_new_ratings_threshold": scheduler_service.min_new_ratings_threshold
    }