from fastapi import APIRouter, HTTPException, Depends, Query, Path
from typing import List, Optional

from app.schemas.book import Book, BookSearchResponse, CategoryResponse, BookDetailed
from app.services.book_service import BookService, get_book_service
from app.api.dependencies import get_current_user

router = APIRouter()

@router.get("/", response_model=dict)
async def get_books(
    skip: int = 0, 
    limit: int = 100,
    current_user: dict = Depends(get_current_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Retrieve all books with pagination.
    """
    result = await book_service.get_books(skip=skip, limit=limit)
    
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

@router.get("/categories", response_model=CategoryResponse)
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

@router.get("/bestsellers", response_model=BookSearchResponse)
async def get_bestsellers(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Number of books per page"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get bestselling books.
    """
    result = await book_service.get_bestsellers(page=page, limit=limit)
    
    if not result["success"]:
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
