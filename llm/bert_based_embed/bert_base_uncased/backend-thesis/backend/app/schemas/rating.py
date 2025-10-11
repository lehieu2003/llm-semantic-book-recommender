from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List
from datetime import datetime


class RatingBase(BaseModel):
    """
    Base schema for rating data.
    """
    isbn13: str = Field(..., min_length=13, max_length=13, description="ISBN13 of the book")
    rating: float = Field(..., ge=1.0, le=5.0, description="Rating from 1.0 to 5.0")
    rating_source: str = Field(default="user", max_length=50, description="Source of the rating")
    weight: Optional[float] = Field(default=1.0, ge=0.0, description="Weight of the rating")

    @validator('isbn13')
    def validate_isbn13(cls, v):
        """Validate ISBN13 format."""
        if not v.isdigit():
            raise ValueError('ISBN13 must contain only digits')
        return v

    @validator('rating')
    def validate_rating(cls, v):
        """Validate rating is between 1 and 5."""
        if not 1.0 <= v <= 5.0:
            raise ValueError('Rating must be between 1.0 and 5.0')
        return v


class RatingCreate(BaseModel):
    """
    Schema for creating a new rating.
    """
    isbn13: str = Field(..., min_length=13, max_length=13, description="ISBN13 of the book")
    rating: float = Field(..., ge=1.0, le=5.0, description="Rating from 1.0 to 5.0")
    rating_source: Optional[str] = Field(default="user", max_length=50, description="Source of the rating")

    @validator('isbn13')
    def validate_isbn13(cls, v):
        """Validate ISBN13 format."""
        if not v.isdigit():
            raise ValueError('ISBN13 must contain only digits')
        return v

    @validator('rating')
    def validate_rating(cls, v):
        """Validate rating is between 1 and 5."""
        if not 1.0 <= v <= 5.0:
            raise ValueError('Rating must be between 1.0 and 5.0')
        return v


class RatingUpdate(BaseModel):
    """
    Schema for updating a rating.
    """
    rating: Optional[float] = Field(None, ge=1.0, le=5.0, description="Rating from 1.0 to 5.0")
    weight: Optional[float] = Field(None, ge=0.0, description="Weight of the rating")

    @validator('rating')
    def validate_rating(cls, v):
        """Validate rating is between 1 and 5."""
        if v is not None and not 1.0 <= v <= 5.0:
            raise ValueError('Rating must be between 1.0 and 5.0')
        return v


class RatingInDB(RatingBase):
    """
    Schema for rating data stored in the database.
    """
    id: int
    user_id: str
    created_at: datetime
    updated_at: datetime


class Rating(BaseModel):
    """
    Schema for rating data returned to the client.
    """
    id: int
    user_id: str
    isbn13: str
    rating: float
    rating_source: str
    weight: float
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RatingResponse(BaseModel):
    """
    Schema for rating response with additional book information.
    """
    id: int
    user_id: str
    isbn13: str
    rating: float
    rating_source: str
    weight: float
    created_at: datetime
    updated_at: datetime
    book_title: Optional[str] = None
    book_author: Optional[str] = None

    class Config:
        from_attributes = True


class BookRatingsResponse(BaseModel):
    """
    Schema for book ratings response.
    """
    isbn13: str
    average_rating: Optional[float] = None
    total_ratings: int = 0
    ratings: List[Rating] = []

    class Config:
        from_attributes = True


class UserRatingResponse(BaseModel):
    """
    Schema for user's specific rating response.
    """
    rating: Optional[Rating] = None
    has_rating: bool = False

    class Config:
        from_attributes = True
        
        
class RatingWithUserDetails(Rating):
    """
    Schema for rating data with user details.
    """
    username: Optional[str] = None
    user_email: Optional[EmailStr] = None
    user_avatar: Optional[str] = None
    
    class Config:
        from_attributes = True
        
        
class BookRatingsWithUserDetailsResponse(BaseModel):
    """
    Schema for book ratings response with user details.
    """
    isbn13: str
    average_rating: Optional[float] = None
    total_ratings: int = 0
    ratings: List[RatingWithUserDetails] = []
    
    class Config:
        from_attributes = True
