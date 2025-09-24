from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Dict
from app.services.book_service import BookService, get_book_service

router = APIRouter()

@router.get("/quick", response_model=Dict)
async def quick_search(
    query: str = Query(..., description="Search query"),
    limit: int = Query(20, ge=1, le=50, description="Number of results to return"),
    book_service: BookService = Depends(get_book_service)
):
    """
    Quick search for books by title, authors, or description.
    """
    result = await book_service.quick_search(query=query, limit=limit)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Search failed"))
    
    return result