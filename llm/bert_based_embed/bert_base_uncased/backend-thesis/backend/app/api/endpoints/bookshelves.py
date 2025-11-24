from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Dict, Optional

from app.services.bookshelf_service import BookshelfService, get_bookshelf_service
from app.schemas.bookshelf import BookshelfItemCreate, BookshelfItemUpdate
from app.api.dependencies import get_current_user

router = APIRouter()

@router.post("/", response_model=Dict)
async def add_book_to_bookshelf(
    isbn13: str = Body(..., embed=True, description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Add a book to user's bookshelf.
    
    Only requires isbn13 parameter - the user_id is automatically extracted from the authentication token.
    Status defaults to 'want_to_read'.
    
    Example request body:
    ```json
    {
        "isbn13": "9780123456789"
    }
    ```
    """
    # Use the authenticated user's ID
    user_id = current_user.get("user_id")
    result = await bookshelf_service.add_book_to_bookshelf(
        user_id=user_id,
        isbn13=isbn13
        # Uses default 'want_to_read' status
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/{isbn13}", response_model=Dict)
async def add_book_to_bookshelf_by_path(
    isbn13: str = Path(..., description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Add a book to user's bookshelf using path parameter.
    
    Alternative endpoint that accepts the ISBN13 directly in the URL path.
    Status defaults to 'want_to_read'.
    """
    # Use the authenticated user's ID
    user_id = current_user.get("user_id")
    result = await bookshelf_service.add_book_to_bookshelf(
        user_id=user_id,
        isbn13=isbn13
        # Uses default 'want_to_read' status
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
    item_data: BookshelfItemUpdate = Body(...),
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Update a bookshelf item.
    
    The user_id is automatically extracted from the authentication token.
    """
    user_id = current_user.get("user_id")
    
    # Build update parameters only with provided fields
    update_params = {"user_id": user_id, "isbn13": isbn13}
    if item_data.status is not None:
        update_params["status"] = item_data.status

    
    result = await bookshelf_service.update_bookshelf_item(**update_params)
    
    if not result["success"]:
        if result.get("error") == "Book not found in bookshelf":
            raise HTTPException(status_code=404, detail="Book not found in bookshelf")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/user", response_model=Dict)
async def get_user_bookshelf(
    status: Optional[str] = Query(None, description="Filter by status"),
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Get current user's bookshelf.
    
    The user_id is automatically extracted from the authentication token.
    """
    user_id = current_user.get("user_id")
    result = await bookshelf_service.get_user_bookshelf(
        user_id=user_id,
        status=status
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/stats", response_model=Dict)
async def get_bookshelf_stats(
    current_user: dict = Depends(get_current_user),
    bookshelf_service: BookshelfService = Depends(get_bookshelf_service)
):
    """
    Get bookshelf statistics for the current user.
    
    The user_id is automatically extracted from the authentication token.
    """
    user_id = current_user.get("user_id")
    result = await bookshelf_service.get_bookshelf_stats(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
