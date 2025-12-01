from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from app.schemas.book import Book

class RecommendationRequest(BaseModel):
    """
    Schema for a recommendation request.
    """
    query: str
    num_results: Optional[int] = 5
    similarity_threshold: Optional[float] = 0.5

class RecommendationResponse(BaseModel):
    """
    Schema for a recommendation response.
    """
    books: List[Book]
    query: str
    similarity_scores: Optional[List[float]] = None

class BookRecommendationItem(BaseModel):
    """
    Schema for a single book recommendation with additional metadata.
    """
    isbn13: str
    title: str
    author: Optional[str] = None
    categories: Optional[List[str]] = None
    rating: Optional[float] = None
    image_url: Optional[str] = None
    similarity_score: float
    source: str
    content_score: Optional[float] = None
    collaborative_score: Optional[float] = None
    emotion_score: Optional[float] = None
    recency_factor: Optional[float] = None
    is_content_based: Optional[bool] = None
    is_collaborative: Optional[bool] = None
    feature_scores: Optional[Dict[str, Any]] = None

class ContentBasedResponse(BaseModel):
    """
    Schema for content-based recommendation response.
    """
    success: bool
    error: Optional[str] = None
    query_book: Optional[Dict[str, Any]] = None
    similar_books: List[BookRecommendationItem] = []

class CollaborativeResponse(BaseModel):
    """
    Schema for collaborative recommendation response.
    """
    success: bool
    error: Optional[str] = None
    similar_books: List[BookRecommendationItem] = []

class HybridRecommendationResponse(BaseModel):
    """
    Schema for hybrid recommendation response.
    """
    success: bool
    error: Optional[str] = None
    recommendations: List[BookRecommendationItem] = []
    weights: Optional[Dict[str, float]] = None

class PersonalizedRecommendationResponse(BaseModel):
    """
    Schema for personalized recommendation response.
    """
    success: bool
    error: Optional[str] = None
    user_id: Optional[str] = None
    recommendations: List[BookRecommendationItem] = []
    has_recent_activity: bool = False

class ExternalBookItem(BaseModel):
    """
    Schema for a single external book item.
    """
    isbn13: str
    isbn10: Optional[str] = None
    title: str
    author: str
    publisher: Optional[str] = None
    publication_year: Optional[int] = None
    categories: Optional[List[str]] = None
    description: Optional[str] = None
    page_count: Optional[int] = None
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    language: Optional[str] = None
    image_url: Optional[str] = None
    info_link: Optional[str] = None
    source: str
    external_id: Optional[str] = None

class ExternalBookRecommendationResponse(BaseModel):
    """
    Schema for external book recommendation response with fallback between local and external sources.
    """
    success: bool
    error: Optional[str] = None
    source: str  # 'local', 'external', or 'local_fallback'
    books: List[Any] = []
    top_similarity: Optional[float] = None
    external_error: Optional[str] = None
    local_results: Optional[bool] = None
    local_books: Optional[List[Any]] = None
