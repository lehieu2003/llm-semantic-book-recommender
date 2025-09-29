from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Dict, Optional

from app.services.bookshelf_service import BookshelfService, get_bookshelf_service
from app.schemas.bookshelf import BookshelfItemCreate, BookshelfItemUpdate
from app.api.dependencies import get_current_user

router = APIRouter()

@router.post("/", response_model=Dict)
async def add_book_to_bookshelf(
    item_data: BookshelfItemCreate,
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Add a book to user's bookshelf.
    """
    # Use the authenticated user's ID
    user_id = current_user.get("user_id")
    result = await bookshelf_service.add_book_to_bookshelf(
        user_id=user_id,
        isbn13=item_data.isbn13,
        status=item_data.status,
        notes=item_data.notes,
        personal_rating=item_data.rating
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.delete("/{isbn13}", response_model=Dict)
async def remove_book_from_bookshelf(
    isbn13: str = Path(..., description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Remove a book from user's bookshelf.
    """
    user_id = current_user.get("user_id")
    result = await bookshelf_service.remove_book_from_bookshelf(
        user_id=user_id,
        isbn13=isbn13
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found in bookshelf":
            raise HTTPException(status_code=404, detail="Book not found in bookshelf")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.put("/{isbn13}", response_model=Dict)
async def update_bookshelf_item(
    isbn13: str = Path(..., description="Book ISBN-13"),
    user_id: str = Query(..., description="User ID"),
    item_data: BookshelfItemUpdate = Body(...),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Update a bookshelf item.
    """
    result = await bookshelf_service.update_bookshelf_item(
        user_id=user_id,
        isbn13=isbn13,
        status=item_data.status,
        notes=item_data.notes,
        personal_rating=item_data.rating
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found in bookshelf":
            raise HTTPException(status_code=404, detail="Book not found in bookshelf")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/user", response_model=Dict)
async def get_user_bookshelf(
    user_id: str = Query(..., description="User ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Get user's bookshelf.
    """
    result = await bookshelf_service.get_user_bookshelf(
        user_id=user_id,
        status=status
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/stats", response_model=Dict)
async def get_bookshelf_stats(
    user_id: str = Query(..., description="User ID"),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Get bookshelf statistics.
    """
    result = await bookshelf_service.get_bookshelf_stats(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
