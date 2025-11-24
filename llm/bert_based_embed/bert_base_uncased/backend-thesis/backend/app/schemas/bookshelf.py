from pydantic import BaseModel, field_serializer
from typing import Optional, List
from datetime import datetime

class BookshelfItemBase(BaseModel):
    """
    Base schema for bookshelf item.
    """
    isbn13: str
    status: Optional[str] = None
    rating: Optional[float] = None 
    date_started: Optional[datetime] = None
    date_finished: Optional[datetime] = None
    
    @field_serializer('date_started', 'date_finished')
    def serialize_dates(self, dt: Optional[datetime], _info) -> Optional[str]:
        """Serialize datetime to ISO format string"""
        return dt.isoformat() if dt else None
    
    class Config:
        from_attributes = True
        arbitrary_types_allowed = True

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
    date_started: Optional[datetime] = None
    date_finished: Optional[datetime] = None
    
    @field_serializer('date_started', 'date_finished')
    def serialize_dates(self, dt: Optional[datetime], _info) -> Optional[str]:
        """Serialize datetime to ISO format string"""
        return dt.isoformat() if dt else None

class BookshelfItem(BookshelfItemBase):
    """
    Schema for a bookshelf item.
    """
    id: str  # Changed from item_id to id to match database schema
    user_id: str
    added_at: datetime  # Changed from created_at to added_at to match database schema
    updated_at: Optional[datetime] = None
    
    @field_serializer('added_at', 'updated_at')
    def serialize_datetime(self, dt: Optional[datetime], _info) -> Optional[str]:
        """Serialize datetime to ISO format string"""
        return dt.isoformat() if dt else None
    
    class Config:
        from_attributes = True

class BookshelfStats(BaseModel):
    """
    Schema for bookshelf statistics.
    """
    total_books: int
    status_counts: dict
    average_rating: Optional[float] = None
    
    class Config:
        from_attributes = True

# Adding the missing classes that are imported in __init__.py
class Bookshelf(BaseModel):
    """
    Schema for a complete bookshelf.
    """
    user_id: str
    items: List[BookshelfItem] = []
    stats: Optional[BookshelfStats] = None
    
    class Config:
        from_attributes = True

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
