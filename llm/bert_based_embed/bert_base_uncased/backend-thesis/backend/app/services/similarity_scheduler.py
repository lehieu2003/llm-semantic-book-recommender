import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from contextlib import asynccontextmanager
import time

logger = logging.getLogger(__name__)

class SimilaritySchedulerService:
    """
    Service for scheduling automatic similarity updates.
    Updates similarities when ratings data changes significantly.
    """
    
    def __init__(self):
        self.is_running = False
        self.task: Optional[asyncio.Task] = None
        self.update_interval_hours = 24  # Update every 24 hours
        self.min_new_ratings_threshold = 100  # Update if 100+ new ratings
    
    async def start_scheduler(self):
        """Start the background scheduler."""
        if self.is_running:
            logger.warning("Scheduler is already running")
            return
        
        self.is_running = True
        self.task = asyncio.create_task(self._scheduler_loop())
        logger.info("Similarity scheduler started")
    
    async def stop_scheduler(self):
        """Stop the background scheduler."""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.task and not self.task.done():
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        logger.info("Similarity scheduler stopped")
    
    async def _scheduler_loop(self):
        """Main scheduler loop that runs in background."""
        while self.is_running:
            try:
                await asyncio.sleep(3600)  # Check every hour
                
                if await self._should_update_similarities():
                    logger.info("Triggering automatic similarity update")
                    await self._update_similarities()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in scheduler loop: {str(e)}")
                # Continue running even if there's an error
                await asyncio.sleep(300)  # Wait 5 minutes before retrying
    
    async def _should_update_similarities(self) -> bool:
        """
        Check if similarities should be updated based on:
        1. Time since last update (24+ hours)
        2. Significant new ratings data
        """
        try:
            from app.services.collaborative_service import get_collaborative_service
            from app.core.database import get_db_connection
            
            collaborative_service = get_collaborative_service()
            status = await collaborative_service.get_similarity_status()
            
            # Check if any computation status indicates need for update
            computation_status = status.get('computation_status', {})            
            # Check time-based update need
            for comp_type, comp_info in computation_status.items():
                if comp_info.get('needs_update', False):
                    logger.info(f"Time-based update needed for {comp_type} similarities")
                    return True
            
            # Check for significant new ratings
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    # Get latest similarity computation time
                    await cur.execute("""
                        SELECT MAX(last_computed) as last_computed 
                        FROM similarity_metadata
                    """)
                    last_computed_result = await cur.fetchone()
                    
                    if not last_computed_result or not last_computed_result['last_computed']:
                        logger.info("No previous computation found, update needed")
                        return True
                    
                    last_computed = last_computed_result['last_computed']
                    
                    # Count new ratings since last computation
                    # Note: If ratings table doesn't have created_at, use total count approach
                    try:
                        await cur.execute("""
                            SELECT COUNT(*) as new_ratings_count
                            FROM ratings 
                            WHERE created_at > %s
                        """, (last_computed,))
                        new_ratings_result = await cur.fetchone()
                        new_ratings_count = new_ratings_result['new_ratings_count'] if new_ratings_result else 0
                    except Exception:
                        # Fallback: check if total ratings count has changed significantly
                        await cur.execute("SELECT COUNT(*) as total_ratings FROM ratings")
                        total_ratings_result = await cur.fetchone()
                        total_ratings = total_ratings_result['total_ratings'] if total_ratings_result else 0
                        
                        # If we don't have created_at, estimate based on total growth
                        # This is a simple heuristic - in production you'd want proper timestamps
                        new_ratings_count = max(0, total_ratings - 1000)  # Assume baseline of 1000
                    
                    if new_ratings_count >= self.min_new_ratings_threshold:
                        logger.info(f"Significant new ratings detected: {new_ratings_count}, update needed")
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking update need: {str(e)}")
            return False
    
    async def _update_similarities(self):
        """Update both item and user similarities with retry logic."""
        max_retries = 3
        retry_delay = 60  # seconds
        
        for attempt in range(max_retries):
            try:
                from app.services.collaborative_service import get_collaborative_service
                
                collaborative_service = get_collaborative_service()
                
                logger.info(f"Starting automatic similarity update (attempt {attempt + 1}/{max_retries})")
                
                # Use smaller thresholds and batch sizes for better reliability
                result = await collaborative_service.compute_all_similarities(
                    item_threshold=0.15,  # Slightly higher threshold to reduce data volume
                    user_threshold=0.15
                )
                
                if result.get('status') == 'completed':
                    logger.info("Automatic similarity update completed successfully")
                    return
                else:
                    logger.error(f"Similarity update failed: {result}")
                    if attempt < max_retries - 1:
                        logger.info(f"Retrying in {retry_delay} seconds...")
                        await asyncio.sleep(retry_delay)
                    
            except Exception as e:
                logger.error(f"Error during automatic similarity update (attempt {attempt + 1}): {str(e)}")
                if attempt < max_retries - 1:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error("All retry attempts failed for similarity update")
                    # Don't raise exception to keep scheduler running
                    return
    
    async def _check_database_health(self) -> bool:
        """Check if database connection is healthy before operations."""
        try:
            from app.core.database import get_db_connection
            
            async with get_db_connection() as conn:
                async with conn.cursor() as cur:
                    await cur.execute("SELECT 1")
                    return True
        except Exception as e:
            logger.error(f"Database health check failed: {str(e)}")
            return False
    
    async def force_update(self):
        """Force an immediate similarity update with health check."""
        logger.info("Forcing immediate similarity update")
        
        # Check database health first
        if not await self._check_database_health():
            logger.error("Database health check failed, skipping similarity update")
            return
            
        await self._update_similarities()

# Global scheduler instance
_scheduler_service: Optional[SimilaritySchedulerService] = None

def get_scheduler_service() -> SimilaritySchedulerService:
    """Get or create the scheduler service instance."""
    global _scheduler_service
    if _scheduler_service is None:
        _scheduler_service = SimilaritySchedulerService()
    return _scheduler_service

@asynccontextmanager
async def scheduler_lifespan():
    """Context manager for scheduler lifecycle."""
    scheduler = get_scheduler_service()
    try:
        await scheduler.start_scheduler()
        yield scheduler
    finally:
        await scheduler.stop_scheduler()