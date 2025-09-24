from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import List, Dict, Optional

from app.services.book_service import BookService, get_book_service
from app.schemas.book import BookCreate, BookUpdate
from app.api.dependencies import get_admin_user

router = APIRouter()

@router.get("/books", response_model=Dict)
async def get_books(
    page: int = Query(1, description="Page number"),
    limit: int = Query(20, description="Items per page"),
    search: Optional[str] = Query(None, description="Search term for title, author, etc."),
    admin_user: dict = Depends(get_admin_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get all books with pagination and optional search (admin only).
    """
    offset = (page - 1) * limit
    result = await book_service.get_all_books(
        limit=limit, 
        offset=offset,
        search=search
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to retrieve books"))
    
    return result

@router.get("/books/{isbn13}", response_model=Dict)
async def get_book_detail(
    isbn13: str = Path(..., description="ISBN13 of the book"),
    admin_user: dict = Depends(get_admin_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get detailed book information by ISBN13 (admin only).
    """
    result = await book_service.get_book_detail(isbn13)
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "Book not found"))
    
    return result

@router.put("/books/{isbn13}", response_model=Dict)
async def edit_book(
    isbn13: str = Path(..., description="ISBN13 of the book to edit"),
    book_data: BookUpdate = Body(...),
    admin_user: dict = Depends(get_admin_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Update book information (admin only).
    """
    # Extract non-None fields for update
    update_data = {k: v for k, v in book_data.dict().items() if v is not None}
    
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    result = await book_service.update_book(isbn13, update_data)
    
    if not result.get("success"):
        if "not found" in result.get("error", "").lower():
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to update book"))
    
    return result

@router.post("/books", response_model=Dict)
async def add_book(
    book_data: BookCreate = Body(...),
    admin_user: dict = Depends(get_admin_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Add a new book (admin only).
    """
    result = await book_service.create_book(book_data.dict())
    
    if not result.get("success"):
        if "already exists" in result.get("error", "").lower():
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to add book"))
    
    return result

@router.delete("/books/{isbn13}", response_model=Dict)
async def delete_book(
    isbn13: str = Path(..., description="ISBN13 of the book to delete"),
    admin_user: dict = Depends(get_admin_user),
    book_service: BookService = Depends(get_book_service)
):
    """
    Delete a book (admin only).
    """
    result = await book_service.delete_book(isbn13)
    
    if not result.get("success"):
        if "not found" in result.get("error", "").lower():
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to delete book"))
    
    return result
