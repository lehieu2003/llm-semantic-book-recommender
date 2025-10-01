from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class Book(BaseModel):
    """
    Basic schema for a book.
    """
    isbn13: str
    title: str
    authors: Optional[str] = ""  # Changed from required to optional with empty string default
    description: Optional[str] = None
    categories: Optional[str] = None
    average_rating: Optional[float] = None
    thumbnail: Optional[str] = None

class BookDetailed(BaseModel):
    """
    Enhanced schema for a book with more details.
    """
    isbn13: str
    isbn10: Optional[str] = None
    title: str
    title_and_subtitle: Optional[str] = None
    authors: Optional[str] = ""  # Changed from required to optional with empty string default
    description: Optional[str] = None
    tagged_description: Optional[str] = None
    thumbnail: Optional[str] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    num_pages: Optional[int] = None
    published_year: Optional[int] = None
    categories: Optional[str] = None
    simple_categories: Optional[str] = None
    # Emotion fields
    emotions: Optional[Dict[str, float]] = None

class BookSearchResult(BaseModel):
    """
    Schema for book search results.
    """
    isbn13: str
    isbn10: Optional[str] = None
    title: str
    title_and_subtitle: Optional[str] = None
    authors: Optional[str] = ""  # Changed from required to optional with empty string default
    description: Optional[str] = None
    image_url: Optional[str] = None  # Maps to thumbnail in response
    thumbnail: Optional[str] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    num_pages: Optional[int] = None
    published_year: Optional[int] = None
    categories: Optional[str] = None
    simple_categories: Optional[str] = None
    similarity: Optional[float] = None

class BookBase(BaseModel):
    """Base Book schema with common attributes."""
    title: str
    authors: str
    title_and_subtitle: Optional[str] = None
    categories: Optional[str] = None
    simple_categories: Optional[str] = None
    description: Optional[str] = None
    tagged_description: Optional[str] = None
    thumbnail: Optional[str] = None
    published_year: Optional[int] = None
    num_pages: Optional[int] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None

class BookCreate(BookBase):
    """Schema for creating a new book."""
    isbn13: str = Field(..., min_length=13, max_length=13)
    isbn10: Optional[str] = Field(None, min_length=10, max_length=10)

class BookUpdate(BaseModel):
    """Schema for updating an existing book."""
    title: Optional[str] = None
    authors: Optional[str] = None
    title_and_subtitle: Optional[str] = None
    categories: Optional[str] = None
    simple_categories: Optional[str] = None
    description: Optional[str] = None
    tagged_description: Optional[str] = None
    thumbnail: Optional[str] = None
    published_year: Optional[int] = None
    num_pages: Optional[int] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    isbn10: Optional[str] = Field(None, min_length=10, max_length=10)
    # Emotion fields
    anger: Optional[float] = None
    disgust: Optional[float] = None
    fear: Optional[float] = None
    joy: Optional[float] = None
    sadness: Optional[float] = None
    surprise: Optional[float] = None
    neutral: Optional[float] = None

class BookSearchResponse(BaseModel):
    """
    Schema for book search response.
    """
    success: bool
    books: List[BookSearchResult]
    pagination: Optional[Dict[str, Any]] = None

class Category(BaseModel):
    """
    Schema for a book category.
    """
    slug: str
    name: str
    icon: str
    book_count: int
    original_name: str

class CategoryResponse(BaseModel):
    """
    Schema for category response.
    """
    success: bool
    categories: List[Category]

class AdvancedSearchParams(BaseModel):
    """
    Schema for advanced search parameters.
    """
    keyword: Optional[str] = Field(None, description="Search in title or title_and_subtitle")
    author: Optional[str] = Field(None, description="Search by author name")
    category: Optional[str] = Field(None, description="Filter by category")
    published_year_from: Optional[int] = Field(None, ge=1000, le=2030, description="Minimum published year")
    published_year_to: Optional[int] = Field(None, ge=1000, le=2030, description="Maximum published year")
    rating_from: Optional[float] = Field(None, ge=0.0, le=5.0, description="Minimum rating")
    rating_to: Optional[float] = Field(None, ge=0.0, le=5.0, description="Maximum rating")
    order_by: Optional[str] = Field("title", description="Order by: title, created_at, updated_at, rating, published_year")
    order_direction: Optional[str] = Field("asc", description="Order direction: asc or desc")
    skip: Optional[int] = Field(0, ge=0, description="Number of records to skip")
    limit: Optional[int] = Field(100, ge=1, le=1000, description="Maximum number of records to return")
