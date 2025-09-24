from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class Book(BaseModel):
    """
    Schema for a book.
    """
    id: int
    title: str
    author: str
    description: Optional[str] = None
    categories: Optional[List[str]] = None
    rating: Optional[float] = None
    image_url: Optional[str] = None

class BookDetailed(BaseModel):
    """
    Enhanced schema for a book with more details.
    """
    isbn13: str
    title: str
    authors: str
    description: Optional[str] = None
    thumbnail: Optional[str] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    num_pages: Optional[int] = None
    published_year: Optional[int] = None
    categories: Optional[str] = None
    simple_categories: Optional[str] = None

class BookSearchResult(BaseModel):
    """
    Schema for book search results.
    """
    isbn13: str
    title: str
    authors: str
    description: Optional[str] = None
    image_url: Optional[str] = None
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
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    language: Optional[str] = None
    page_count: Optional[int] = None
    categories: Optional[str] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    description: Optional[str] = None
    thumbnail: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    buy_link: Optional[str] = None

class BookCreate(BookBase):
    """Schema for creating a new book."""
    isbn13: str = Field(..., min_length=13, max_length=13)
    isbn10: Optional[str] = Field(None, min_length=10, max_length=10)

class BookUpdate(BaseModel):
    """Schema for updating an existing book."""
    title: Optional[str] = None
    authors: Optional[str] = None
    publisher: Optional[str] = None
    publication_date: Optional[str] = None
    language: Optional[str] = None
    page_count: Optional[int] = None
    categories: Optional[str] = None
    average_rating: Optional[float] = None
    ratings_count: Optional[int] = None
    description: Optional[str] = None
    thumbnail: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    buy_link: Optional[str] = None
    isbn10: Optional[str] = Field(None, min_length=10, max_length=10)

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
