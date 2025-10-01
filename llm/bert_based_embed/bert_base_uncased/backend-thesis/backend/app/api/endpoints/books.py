from fastapi import APIRouter, HTTPException, Depends, Query, Path
from typing import List, Optional

from app.schemas.book import Book, BookSearchResponse, CategoryResponse, BookDetailed, AdvancedSearchParams
from app.services.book_service import BookService, get_book_service
from app.api.dependencies import get_current_user

router = APIRouter()

@router.get("/", response_model=dict)
async def get_books(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of records to return"),
    keyword: Optional[str] = Query(None, description="Search in title or title_and_subtitle"),
    author: Optional[str] = Query(None, description="Search by author name"),
    category: Optional[str] = Query(None, description="Filter by category"),
    published_year_from: Optional[int] = Query(None, ge=1000, le=2030, description="Minimum published year"),
    published_year_to: Optional[int] = Query(None, ge=1000, le=2030, description="Maximum published year"),
    rating_from: Optional[float] = Query(None, ge=0.0, le=5.0, description="Minimum rating"),
    rating_to: Optional[float] = Query(None, ge=0.0, le=5.0, description="Maximum rating"),
    order_by: str = Query("title", description="Order by: title, created_at, updated_at, rating, published_year"),
    order_direction: str = Query("asc", description="Order direction: asc or desc"),
    current_user: dict = Depends(get_current_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Retrieve books with advanced search and filtering capabilities.
    
    Parameters:
    - keyword: Search in title or title_and_subtitle
    - author: Search by author name
    - category: Filter by category
    - published_year_from/to: Filter by publication year range
    - rating_from/to: Filter by rating range
    - order_by: Sort by title, created_at, updated_at, rating, or published_year
    - order_direction: Sort direction (asc or desc)
    """
    # Create search params object
    search_params = AdvancedSearchParams(
        keyword=keyword,
        author=author,
        category=category,
        published_year_from=published_year_from,
        published_year_to=published_year_to,
        rating_from=rating_from,
        rating_to=rating_to,
        order_by=order_by,
        order_direction=order_direction,
        skip=skip,
        limit=limit
    )
    
    result = await book_service.advanced_search_books(search_params)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/trending", response_model=BookSearchResponse)
async def get_trending_books(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Number of books per page"),
    sort_by: str = Query("rating", description="Sort by: rating, popularity, or newest"),
    current_user: dict = Depends(get_current_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get trending books for explore page.
    """
    result = await book_service.get_trending_books(page=page, limit=limit, sort_by=sort_by)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/categories", response_model=dict)
async def get_categories(
    current_user: dict = Depends(get_current_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get all available book categories.
    """
    result = await book_service.get_categories()
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/categories/{category_slug}", response_model=BookSearchResponse)
async def get_category_books(
    category_slug: str = Path(..., description="Category slug"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(12, ge=1, le=100, description="Number of books per page"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get books by category.
    """
    result = await book_service.get_category_books(
        category_slug=category_slug, 
        page=page, 
        limit=limit
    )
    
    if not result["success"]:
        if result.get("error") == "Category not found":
            raise HTTPException(status_code=404, detail="Category not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result



@router.get("/{isbn13}", response_model=dict)
async def get_book(
    isbn13: str,
    book_service: BookService = Depends(get_book_service)
):
    """
    Retrieve a specific book by its ISBN13.
    """
    result = await book_service.get_book(isbn13=isbn13)
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
