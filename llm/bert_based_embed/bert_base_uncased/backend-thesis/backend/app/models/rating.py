"""
Rating model for database operations.
"""
from datetime import datetime
from typing import Optional, Dict, Any


class Rating:
    """
    Rating model representing a user's rating for a book.
    """
    
    def __init__(
        self,
        id: Optional[int] = None,
        user_id: str = None,
        isbn13: str = None,
        rating: float = None,
        rating_source: str = None,
        weight: float = 1.0,
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None
    ):
        self.id = id
        self.user_id = user_id
        self.isbn13 = isbn13
        self.rating = rating
        self.rating_source = rating_source
        self.weight = weight
        self.created_at = created_at
        self.updated_at = updated_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert rating to dictionary."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "isbn13": self.isbn13,
            "rating": self.rating,
            "rating_source": self.rating_source,
            "weight": self.weight,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Rating':
        """Create Rating instance from dictionary."""
        return cls(
            id=data.get("id"),
            user_id=data.get("user_id"),
            isbn13=data.get("isbn13"),
            rating=data.get("rating"),
            rating_source=data.get("rating_source"),
            weight=data.get("weight", 1.0),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at")
        )
