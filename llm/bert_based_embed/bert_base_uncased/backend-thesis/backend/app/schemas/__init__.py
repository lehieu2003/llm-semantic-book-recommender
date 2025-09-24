"""
Schema package

This package contains Pydantic models used for data validation, serialization, and 
documentation. These schemas define the structure of request and response objects
in the API.
"""

from .book import Book
from .recommendation import RecommendationRequest, RecommendationResponse
from .bookshelf import Bookshelf, BookshelfCreate, BookshelfUpdate, BookshelfItem, BookshelfItemBase, BookshelfItemCreate, BookshelfItemUpdate, BookshelfStats
from .chat import Chat, ChatCreate, ChatResponse, ChatSession, ChatSessionCreate, ChatSessionUpdate, ChatMessage, ChatMessageCreate, ChatHistory
from .favorite import Favorite, FavoriteCreate, FavoriteItem, FavoriteItemBase, FavoriteItemCreate, FavoriteItemUpdate, FavoriteStats
from .semantic import SemanticRequest, SemanticResponse
from .user import User, UserCreate, UserUpdate, UserLogin

__all__ = [
    "Book", 
    "RecommendationRequest", 
    "RecommendationResponse",
    "Bookshelf",
    "BookshelfCreate",
    "BookshelfUpdate",
    "BookshelfItem",
    "BookshelfItemBase",
    "BookshelfItemCreate",
    "BookshelfItemUpdate",
    "BookshelfStats",
    "Chat",
    "ChatCreate",
    "ChatResponse",
    "ChatSession",
    "ChatSessionCreate",
    "ChatSessionUpdate",
    "ChatMessage",
    "ChatMessageCreate",
    "ChatHistory",
    "Favorite",
    "FavoriteCreate",
    "FavoriteItem",
    "FavoriteItemBase",
    "FavoriteItemCreate",
    "FavoriteItemUpdate",
    "FavoriteStats",
    "SemanticRequest",
    "SemanticResponse",
    "User",
    "UserCreate",
    "UserUpdate",
    "UserLogin"
]
