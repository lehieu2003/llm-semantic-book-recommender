from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Dict, Optional
from app.services.book_service import BookService, get_book_service

router = APIRouter()

@router.get("/stats", response_model=Dict)
async def get_home_stats(
    book_service: BookService = Depends(get_book_service)
):
    """
    Get home page statistics.
    """
    result = await book_service.get_home_stats()
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get stats"))
    
    return result

@router.get("/new-releases", response_model=Dict)
async def get_new_releases(
    limit: int = Query(12, ge=1, le=50, description="Number of books to return"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get new releases for home page.
    """
    result = await book_service.get_new_releases(limit=limit)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get new releases"))
    
    return result

@router.get("/bestsellers", response_model=Dict)
async def get_home_bestsellers(
    limit: int = Query(12, ge=1, le=50, description="Number of books to return"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get bestsellers for home page.
    """
    result = await book_service.get_bestsellers(limit=limit, page=1)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get bestsellers"))
    
    return result

@router.get("/top-rated", response_model=Dict)
async def get_top_rated(
    limit: int = Query(12, ge=1, le=50, description="Number of books to return"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get top rated books for home page.
    """
    result = await book_service.get_top_rated(limit=limit)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get top rated books"))
    
    return result

@router.get("/personalized", response_model=Dict)
async def get_personalized_recommendations(
    user_id: Optional[str] = Query(None, description="User ID for personalization"),
    limit: int = Query(12, ge=1, le=50, description="Number of books to return"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Get personalized recommendations for home page.
    """
    result = await book_service.get_personalized_recommendations(user_id=user_id, limit=limit)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get personalized recommendations"))
    
    return result