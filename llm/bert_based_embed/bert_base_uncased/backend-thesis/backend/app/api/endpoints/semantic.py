from fastapi import APIRouter, Depends, Query
from typing import Optional

from app.schemas.book import BookSearchResponse
from app.schemas.semantic import SemanticSearchRequest
from app.services.semantic_service import SemanticSearch

router = APIRouter()

@router.get("/", response_model=BookSearchResponse)
async def search_books(
    query: str = Query(..., description="Search query"),
    top_k: int = Query(5, ge=1, le=50, description="Number of results to return"),
    search_type: str = Query("semantic", description="Search type: semantic or exact")
):
    """
    Search books using BERT-based semantic search.
    
    - **query**: The search query
    - **top_k**: Number of results to return (max 50)
    - **search_type**: Search type, either "semantic" (default) or "exact"
    """
    # Perform semantic search
    search_results = await SemanticSearch.search(query, top_k, search_type)
    
    # Return formatted response
    return {
        "success": True,
        "books": search_results,
        "pagination": {
            "total": len(search_results),
            "page": 1,
            "limit": top_k
        }
    }

@router.post("/", response_model=BookSearchResponse)
async def search_books_post(request: SemanticSearchRequest):
    """
    Search books using BERT-based semantic search (POST method).
    
    - **query**: The search query
    - **top_k**: Number of results to return (max 50)
    - **search_type**: Search type, either "semantic" (default) or "exact"
    """
    # Perform semantic search
    search_results = await SemanticSearch.search(
        request.query, 
        request.top_k, 
        request.search_type
    )
    
    # Return formatted response
    return {
        "success": True,
        "books": search_results,
        "pagination": {
            "total": len(search_results),
            "page": 1,
            "limit": request.top_k
        }
    }
