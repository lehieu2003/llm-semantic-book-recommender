from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel
from app.services.chat_based_recommendation_service import get_chat_based_recommendation_service
from app.api.dependencies import get_current_user
from app.schemas.book import Book

router = APIRouter()

class BookRecommendationItem(BaseModel):
    """Schema for book recommendation items"""
    isbn13: str
    title: Optional[str] = None
    authors: Optional[str] = None
    categories: Optional[str] = None
    thumbnail: Optional[str] = None
    description: Optional[str] = None
    similarity_score: Optional[float] = None
    recommendation_reason: Optional[str] = None
    search_method: Optional[str] = None

    class Config:
        from_attributes = True


class ChatBasedRecommendationRequest(BaseModel):
    """Request model for chat-based recommendations"""
    conversation_id: Optional[str] = None
    days_back: int = 30
    limit: int = 10


class ChatBasedRecommendationResponse(BaseModel):
    """Response model for chat-based recommendations"""
    success: bool
    recommendations: List[BookRecommendationItem] = []
    metadata: Dict[str, Any] = {}
    error: Optional[str] = None

@router.get(
    "/conversation-based/{conversation_id}",
    response_model=ChatBasedRecommendationResponse,
    summary="Get Conversation-Specific Recommendations",
    description="""
    Get book recommendations based on a specific conversation's book sharing context.
    Useful for in-chat recommendation features.
    """
)
async def get_conversation_based_recommendations(
    conversation_id: str,
    limit: int = Query(5, ge=1, le=20, description="Number of recommendations to return"),
    service: get_chat_based_recommendation_service = Depends(get_chat_based_recommendation_service),
    current_user: dict = Depends(get_current_user)
):
    """
    Get recommendations based on a specific conversation's context
    
    This endpoint is optimized for real-time conversation recommendations
    where users want book suggestions based on the current chat context.
    """
    try:
        user_id = current_user["user_id"]
        
        # Get conversation-specific recommendations
        result = await service.get_conversation_based_recommendations(
            conversation_id=conversation_id,
            current_user_id=user_id,
            limit=limit
        )
        
        return ChatBasedRecommendationResponse(**result)
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate conversation-based recommendations: {str(e)}"
        )