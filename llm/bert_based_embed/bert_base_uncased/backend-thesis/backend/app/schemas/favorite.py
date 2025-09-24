from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class FavoriteItemBase(BaseModel):
    """
    Base schema for favorite item.
    """
    isbn13: str
    tags: Optional[List[str]] = None
    notes: Optional[str] = None

class FavoriteItemCreate(FavoriteItemBase):
    """
    Schema for creating a new favorite item.
    """
    user_id: Optional[str] = None

class FavoriteItemUpdate(BaseModel):
    """
    Schema for updating a favorite item.
    """
    tags: Optional[List[str]] = None
    notes: Optional[str] = None

class FavoriteItem(FavoriteItemBase):
    """
    Schema for a favorite item.
    """
    favorite_id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

class FavoriteStats(BaseModel):
    """
    Schema for favorites statistics.
    """
    total_favorites: int
    popular_tags: List[dict]

# Adding the missing classes that are imported in __init__.py
class Favorite(BaseModel):
    """
    Schema for a user's favorites collection.
    """
    user_id: str
    items: List[FavoriteItem] = []
    stats: Optional[FavoriteStats] = None

class FavoriteCreate(BaseModel):
    """
    Schema for creating a new favorite.
    """
    isbn13: str
    user_id: str
    tags: Optional[List[str]] = None
    notes: Optional[str] = None
