
from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from app.services.chat_service import ChatService, get_chat_service
from app.schemas.chat import ChatSessionCreate, ChatSessionUpdate, ChatMessageCreate
from app.api.dependencies import get_current_user

router = APIRouter()

class Payload(BaseModel):
    dwell_seconds: Optional[int] = 0
    book_id: Optional[UUID] = None
    status: Optional[str] = None

class EventCreate(BaseModel):
    action: str
    source: str
    payload: Payload

class Event(BaseModel):
    id: UUID
    created_at: datetime
    action: str
    source: str
    payload: Payload

class InteractionScore(BaseModel):
    user_id: UUID
    book_id: UUID
    score: float
    updated_at: datetime