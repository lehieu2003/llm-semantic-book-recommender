
import asyncio
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db_session
from app.models.event import EventCreate
from app.services.chat_service import ChatService, get_chat_service
from app.schemas.chat import ChatSessionCreate, ChatSessionUpdate, ChatMessageCreate
from app.api.dependencies import get_current_user
from app.services.event_service import EventService, get_event_service
from app.services.user_book_interaction import batch_update_scores_for_user

router = APIRouter()

@router.post("/event-source", response_model=Dict)
async def create_event_source(
    event_source_data: EventCreate,
    current_user: dict = Depends(get_current_user),
    event_service: EventService = Depends(get_event_service)
):
    """
    Create a new event source.
    """
    user_id = current_user.get("user_id")
    event_source_data.source  = user_id
    return await event_service.create_event(event_source_data)

@router.post("/batch-update-scores", response_model=Dict)
async def batch_update_scores(
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores for a user.
    """
    asyncio.create_task(batch_update_scores(db))
    return {"success": True, "message": "Scores updated successfully"}

@router.post("/batch-update-scores/{user_id}", response_model=Dict)
async def batch_update_scores_for_user(
    user_id: UUID,
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores for a user.
    """
    asyncio.create_task(batch_update_scores_for_user(db, user_id))
    return {"success": True, "message": "Scores updated successfully"}