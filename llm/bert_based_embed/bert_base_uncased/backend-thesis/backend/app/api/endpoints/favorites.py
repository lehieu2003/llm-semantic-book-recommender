from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Dict, Optional, List

from app.services.favorite_service import FavoriteService, get_favorite_service
from app.schemas.favorite import FavoriteItemCreate, FavoriteItemUpdate
from app.api.dependencies import get_current_user

router = APIRouter()

@router.post("/", response_model=Dict)
async def add_book_to_favorites(
    isbn13: str = Body(..., embed=True, description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Add a book to user's favorites.
    
    Only requires isbn13 parameter - the user_id is automatically extracted from the authentication token.
    
    Example request body:
    ```json
    {
        "isbn13": "9780123456789"
    }
    ```
    """
    user_id = current_user.get("user_id")
    result = await favorite_service.add_book_to_favorites(
        user_id=user_id,
        isbn13=isbn13
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/{isbn13}", response_model=Dict)
async def add_book_to_favorites_by_path(
    isbn13: str = Path(..., description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Add a book to user's favorites using path parameter.
    
    Alternative endpoint that accepts the ISBN13 directly in the URL path.
    """
    user_id = current_user.get("user_id")
    result = await favorite_service.add_book_to_favorites(
        user_id=user_id,
        isbn13=isbn13
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.delete("/{isbn13}", response_model=Dict)
async def remove_book_from_favorites(
    isbn13: str = Path(..., description="Book ISBN-13"),
    current_user: dict = Depends(get_current_user),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Remove a book from user's favorites.
    """
    user_id = current_user.get("user_id")
    result = await favorite_service.remove_book_from_favorites(
        user_id=user_id,
        isbn13=isbn13
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found in favorites":
            raise HTTPException(status_code=404, detail="Book not found in favorites")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.put("/{isbn13}", response_model=Dict)
async def update_favorite_item(
    isbn13: str = Path(..., description="Book ISBN-13"),
    user_id: str = Query(..., description="User ID"),
    item_data: FavoriteItemUpdate = Body(...),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Update a favorite item.
    """
    result = await favorite_service.update_favorite_item(
        user_id=user_id,
        isbn13=isbn13,
        tags=item_data.tags,
        notes=item_data.notes
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found in favorites":
            raise HTTPException(status_code=404, detail="Book not found in favorites")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/user", response_model=Dict)
async def get_user_favorites(
    user_id: str = Query(..., description="User ID"),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Get user's favorites.
    """
    result = await favorite_service.get_user_favorites(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/tags", response_model=Dict)
async def get_popular_favorite_tags(
    user_id: str = Query(..., description="User ID"),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Get popular favorite tags for a user.
    """
    result = await favorite_service.get_popular_favorite_tags(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/stats", response_model=Dict)
async def get_favorites_stats(
    user_id: str = Query(..., description="User ID"),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Get favorites statistics.
    """
    result = await favorite_service.get_favorites_stats(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.get("/check/{isbn13}", response_model=Dict)
async def is_book_favorited(
    isbn13: str = Path(..., description="Book ISBN-13"),
    user_id: str = Query(..., description="User ID"),
    favorite_service: FavoriteService = Depends(get_favorite_service)
):
    """
    Check if a book is in user's favorites.
    """
    result = await favorite_service.is_book_favorited(
        user_id=user_id,
        isbn13=isbn13
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
