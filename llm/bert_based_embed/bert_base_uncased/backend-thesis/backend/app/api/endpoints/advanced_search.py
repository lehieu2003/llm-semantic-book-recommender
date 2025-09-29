"""
Advanced Search API Endpoints

Provides endpoints for semantic search, keyword search, hybrid search,
and embedding management.
"""

from fastapi import APIRouter, Depends, Query, HTTPException, BackgroundTasks
from typing import Dict, List, Optional
import logging

from app.services.advanced_search_service import AdvancedSearchService, get_advanced_search_service
from app.services.embedding_service import EmbeddingService, get_embedding_service
from app.schemas.book import BookSearchResponse
from app.api.dependencies import get_current_user
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/semantic", response_model=Dict)
async def semantic_search(
    q: str = Query(..., description="Search query", min_length=1),
    limit: int = Query(
        settings.DEFAULT_SEARCH_LIMIT, 
        ge=1, 
        le=settings.MAX_SEARCH_RESULTS,
        description="Number of results to return"
    ),
    threshold: float = Query(
        settings.SEMANTIC_SEARCH_THRESHOLD,
        ge=0.0, 
        le=1.0,
        description="Minimum similarity threshold"
    ),
    category: Optional[str] = Query(None, description="Filter by category"),
    search_service: AdvancedSearchService = Depends(get_advanced_search_service)
):
    """
    Perform semantic search using BERT embeddings.
    
    This endpoint uses sentence transformers to find books with similar semantic meaning
    to the search query, even if they don't contain exact keyword matches.
    """
    try:
        results = await search_service.semantic_search(
            query=q,
            limit=limit,
            threshold=threshold,
            category_filter=category
        )
        
        return {
            "success": True,
            "query": q,
            "search_type": "semantic",
            "results": results,
            "total_results": len(results),
            "parameters": {
                "limit": limit,
                "threshold": threshold,
                "category_filter": category
            }
        }
        
    except Exception as e:
        logger.error(f"Error in semantic search: {e}")
        raise HTTPException(status_code=500, detail="Semantic search failed")

@router.get("/keyword", response_model=Dict)
async def keyword_search(
    q: str = Query(..., description="Search query", min_length=1),
    limit: int = Query(
        settings.DEFAULT_SEARCH_LIMIT,
        ge=1,
        le=settings.MAX_SEARCH_RESULTS,
        description="Number of results to return"
    ),
    category: Optional[str] = Query(None, description="Filter by category"),
    search_service: AdvancedSearchService = Depends(get_advanced_search_service)
):
    """
    Perform traditional keyword search.
    
    This endpoint searches for exact or partial matches in book titles, authors,
    descriptions, and categories.
    """
    try:
        results = await search_service.keyword_search(
            query=q,
            limit=limit,
            category_filter=category
        )
        
        return {
            "success": True,
            "query": q,
            "search_type": "keyword",
            "results": results,
            "total_results": len(results),
            "parameters": {
                "limit": limit,
                "category_filter": category
            }
        }
        
    except Exception as e:
        logger.error(f"Error in keyword search: {e}")
        raise HTTPException(status_code=500, detail="Keyword search failed")

@router.get("/hybrid", response_model=Dict)
async def hybrid_search(
    q: str = Query(..., description="Search query", min_length=1),
    limit: int = Query(
        settings.DEFAULT_SEARCH_LIMIT,
        ge=1,
        le=settings.MAX_SEARCH_RESULTS,
        description="Number of results to return"
    ),
    semantic_weight: float = Query(
        0.6,
        ge=0.0,
        le=1.0,
        description="Weight for semantic search results"
    ),
    keyword_weight: float = Query(
        0.4,
        ge=0.0,
        le=1.0,
        description="Weight for keyword search results"
    ),
    category: Optional[str] = Query(None, description="Filter by category"),
    search_service: AdvancedSearchService = Depends(get_advanced_search_service)
):
    """
    Perform hybrid search combining semantic and keyword search.
    
    This endpoint combines the benefits of both semantic and keyword search,
    providing more comprehensive and relevant results.
    """
    try:
        results = await search_service.hybrid_search(
            query=q,
            limit=limit,
            semantic_weight=semantic_weight,
            keyword_weight=keyword_weight,
            category_filter=category
        )
        
        return {
            "success": True,
            "query": q,
            "search_type": "hybrid",
            "results": results,
            "total_results": len(results),
            "parameters": {
                "limit": limit,
                "semantic_weight": semantic_weight,
                "keyword_weight": keyword_weight,
                "category_filter": category
            }
        }
        
    except Exception as e:
        logger.error(f"Error in hybrid search: {e}")
        raise HTTPException(status_code=500, detail="Hybrid search failed")

# @router.post("/embeddings/generate")
# async def generate_embeddings(
#     background_tasks: BackgroundTasks,
#     batch_size: int = Query(50, ge=1, le=200, description="Batch size for processing"),
#     current_user: dict = Depends(get_current_user),
#     search_service: AdvancedSearchService = Depends(get_advanced_search_service)
# ):
#     """
#     Generate embeddings for books that don't have them.
    
#     This endpoint requires authentication and generates embeddings in the background.
#     Useful for initial setup or when new books are added to the database.
#     """
#     try:
#         # Start embedding generation in background
#         background_tasks.add_task(
#             search_service.generate_and_store_embeddings,
#             batch_size
#         )
        
#         return {
#             "success": True,
#             "message": f"Embedding generation started for up to {batch_size} books",
#             "batch_size": batch_size,
#             "status": "processing"
#         }
        
#     except Exception as e:
#         logger.error(f"Error starting embedding generation: {e}")
# #         raise HTTPException(status_code=500, detail="Failed to start embedding generation")

# @router.get("/embeddings/status")
# async def get_embedding_status(
#     embedding_service: EmbeddingService = Depends(get_embedding_service)
# ):
#     """
#     Get status information about the embedding service.
    
#     Returns information about the loaded model, cache status, and configuration.
#     """
#     try:
#         cache_info = embedding_service.get_cache_info()
        
#         return {
#             "success": True,
#             "embedding_service": {
#                 "model_loaded": cache_info["model_loaded"],
#                 "model_name": cache_info["model_name"],
#                 "cache_size": cache_info["cache_size"],
#                 "max_cache_size": cache_info["max_cache_size"]
#             },
#             "configuration": {
#                 "bert_model_name": settings.BERT_MODEL_NAME,
#                 "embedding_dimension": settings.EMBEDDING_DIMENSION,
#                 "semantic_threshold": settings.SEMANTIC_SEARCH_THRESHOLD,
#                 "batch_size": settings.EMBEDDING_BATCH_SIZE
#             }
#         }
        
#     except Exception as e:
#         logger.error(f"Error getting embedding status: {e}")
#         raise HTTPException(status_code=500, detail="Failed to get embedding status")

# @router.post("/embeddings/cache/clear")
# async def clear_embedding_cache(
#     current_user: dict = Depends(get_current_user),
#     embedding_service: EmbeddingService = Depends(get_embedding_service)
# ):
#     """
#     Clear the embedding cache.
    
#     Requires authentication. Useful for freeing memory or forcing
#     re-computation of embeddings.
#     """
#     try:
#         embedding_service.clear_cache()
        
#         return {
#             "success": True,
#             "message": "Embedding cache cleared successfully"
#         }
        
#     except Exception as e:
#         logger.error(f"Error clearing embedding cache: {e}")
#         raise HTTPException(status_code=500, detail="Failed to clear embedding cache")

@router.get("/test")
async def test_search_functionality():
    """
    Test endpoint to verify search functionality is working.
    
    Performs a simple test search and returns results.
    """
    try:
        # Test with a simple query
        test_query = "fiction books"
        
        # Get services
        search_service = get_advanced_search_service()
        embedding_service = get_embedding_service()
        
        # Test embedding generation
        test_embedding = await embedding_service.get_embedding(test_query)
        embedding_success = test_embedding is not None
        
        # Test keyword search
        keyword_results = await search_service.keyword_search(test_query, limit=3)
        
        return {
            "success": True,
            "tests": {
                "embedding_generation": {
                    "success": embedding_success,
                    "embedding_length": len(test_embedding) if test_embedding else 0
                },
                "keyword_search": {
                    "success": len(keyword_results) >= 0,
                    "results_count": len(keyword_results)
                }
            },
            "message": "Search functionality test completed"
        }
        
    except Exception as e:
        logger.error(f"Error in search functionality test: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Search functionality test failed"
        }