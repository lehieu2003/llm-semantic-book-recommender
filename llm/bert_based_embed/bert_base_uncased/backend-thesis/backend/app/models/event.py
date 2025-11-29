from datetime import datetime
from uuid import UUID
from fastapi import APIRouter
from typing import Optional
from pydantic import BaseModel

router = APIRouter()

class Payload(BaseModel):
    dwell_seconds: Optional[int] = 0
    book_id: Optional[str] = None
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
    book_id: str
    score: float
    updated_at: datetime