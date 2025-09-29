from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class BookshelfItemBase(BaseModel):
    """
    Base schema for bookshelf item.
    """
    isbn13: str
    status: str
    notes: Optional[str] = None
    rating: Optional[float] = None  # Field name kept as 'rating' in API schema for backward compatibility

class BookshelfItemCreate(BookshelfItemBase):
    """
    Schema for creating a new bookshelf item.
    """
    user_id: Optional[str] = None

class BookshelfItemUpdate(BaseModel):
    """
    Schema for updating a bookshelf item.
    """
    status: Optional[str] = None
    notes: Optional[str] = None
    rating: Optional[float] = None

class BookshelfItem(BookshelfItemBase):
    """
    Schema for a bookshelf item.
    """
    id: str  # Changed from item_id to id to match database schema
    user_id: str
    added_at: datetime  # Changed from created_at to added_at to match database schema
    updated_at: datetime

class BookshelfStats(BaseModel):
    """
    Schema for bookshelf statistics.
    """
    total_books: int
    status_counts: dict
    average_rating: Optional[float] = None

# Adding the missing classes that are imported in __init__.py
class Bookshelf(BaseModel):
    """
    Schema for a complete bookshelf.
    """
    user_id: str
    items: List[BookshelfItem] = []
    stats: Optional[BookshelfStats] = None

class BookshelfCreate(BaseModel):
    """
    Schema for creating a new bookshelf.
    """
    user_id: str

class BookshelfUpdate(BaseModel):
    """
    Schema for updating a bookshelf.
    """
    pass  # No fields needed for now as bookshelf updates are done at the item level
