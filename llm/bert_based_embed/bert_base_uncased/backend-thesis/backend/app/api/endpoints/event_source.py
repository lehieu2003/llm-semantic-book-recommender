from uuid import UUID
from fastapi import APIRouter, Depends
from typing import Dict
from sqlalchemy.orm import Session
from app.core.database import get_db_session
from app.models.event import EventCreate
from app.services.behavior_colab import batch_update_user_similarity, build_user_item_matrix
from app.api.dependencies import get_current_user
from app.services.event_service import EventService, get_event_service
from app.services.user_book_interaction import batch_update_scores, batch_update_scores_for_user
import asyncio

router = APIRouter()

@router.post("/event-source", response_model=Dict)
async def create_event_source(
    event_source_data: EventCreate,
    current_user: dict = Depends(get_current_user),
    event_service: EventService = Depends(get_event_service),
    db: Session = Depends(get_db_session)
):
    """
    Create a new event source.
    """
    user_id = current_user.get("user_id")
    event_source_data.source  = user_id
    await event_service.create_event(event_source_data)
    asyncio.create_task(asyncio.to_thread(batch_update_scores_for_user, db, str(user_id)))
    return {"success": True, "message": "Event created successfully"}


@router.post("/batch-update-scores", response_model=Dict)
async def batch_update_scores_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores for a user.
    """
    batch_update_scores(db)
    return {"success": True, "message": "Scores updated successfully"}

# @router.post("/batch-update-scores/{user_id}", response_model=Dict)
# async def batch_update_scores_for_user_endpoint(
#     user_id: UUID,
#     db: Session = Depends(get_db_session)
# ):
#     """
#     Batch update scores for a user.
#     """
#     batch_update_scores_for_user(db, user_id)
#     return {"success": True, "message": "Scores updated successfully"}

# Endpoint to build user-item matrix sau 1 thoi gian su dung
@router.post("/build-user-item-matrix", response_model=Dict)
async def build_user_item_matrix_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Build user item matrix.
    """
    batch_update_user_similarity(db)
    return {"success": True, "message": "User item matrix built successfully"}