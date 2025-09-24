from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Optional
from app.schemas.recommendation import (
    RecommendationRequest, 
    RecommendationResponse, 
    ContentBasedResponse,
    CollaborativeResponse,
    HybridRecommendationResponse,
    PersonalizedRecommendationResponse,
    ExternalBookRecommendationResponse
)
from app.services.recommendation_service import RecommendationService, get_recommendation_service

router = APIRouter()

@router.post("/", response_model=RecommendationResponse)
async def get_recommendations(
    request: RecommendationRequest,
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Get book recommendations based on a query using semantic search.
    """
    return await recommendation_service.get_recommendations(request)

@router.get("/personalized", response_model=RecommendationResponse)
async def get_personalized_recommendations(
    user_id: str = Query(..., description="User ID for personalized recommendations"),
    num_results: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Get personalized book recommendations based on user's reading history and favorites.
    """
    return await recommendation_service.get_user_based_recommendations(
        user_id=user_id,
        num_results=num_results
    )

@router.get("/popular", response_model=RecommendationResponse)
async def get_popular_recommendations(
    num_results: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Get popular book recommendations based on ratings.
    """
    popular_books = await recommendation_service._get_popular_books(num_results)
    return RecommendationResponse(
        books=popular_books,
        query="popular_books",
        similarity_scores=[0.9] * len(popular_books)  # High confidence for popular books
    )

@router.get("/content-based/{isbn13}", response_model=ContentBasedResponse)
async def get_content_based_recommendations(
    isbn13: str,
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations to return"),
    threshold: float = Query(0.3, ge=0, le=1, description="Similarity threshold (0-1)"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Lấy gợi ý sách dựa trên nội dung của một cuốn sách (Content-based filtering).
    
    Hệ thống sẽ sử dụng BERT embeddings để tìm các cuốn sách có nội dung tương tự.
    """
    result = await recommendation_service.get_content_based_recommendations(
        isbn13=isbn13,
        limit=limit,
        threshold=threshold
    )
    
    if not result.get("success", False):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Content-based recommendation failed")
        )
    
    return result

@router.get("/collaborative/{user_id}", response_model=CollaborativeResponse)
async def get_collaborative_recommendations(
    user_id: str,
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations to return"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Lấy gợi ý sách dựa trên hành vi của người dùng tương tự (Collaborative filtering).
    
    Hệ thống sẽ tìm người dùng tương tự và gợi ý sách họ thích mà người dùng hiện tại chưa đọc.
    """
    result = await recommendation_service.get_collaborative_recommendations(
        user_id=user_id,
        limit=limit
    )
    
    if not result.get("success", False):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Collaborative recommendation failed")
        )
    
    return result

@router.get("/hybrid/{user_id}", response_model=HybridRecommendationResponse)
async def get_hybrid_recommendations(
    user_id: str,
    isbn13: Optional[str] = Query(None, description="Optional ISBN-13 for content-based component"),
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations to return"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Lấy gợi ý sách sử dụng phương pháp hybrid (kết hợp content-based và collaborative).
    
    Hệ thống sẽ tự động điều chỉnh trọng số giữa hai phương pháp dựa trên lượng dữ liệu của người dùng.
    """
    result = await recommendation_service.get_hybrid_recommendations(
        user_id=user_id,
        isbn13=isbn13,
        limit=limit
    )
    
    if not result.get("success", False):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Hybrid recommendation failed")
        )
    
    return result

@router.get("/personalized/{user_id}", response_model=PersonalizedRecommendationResponse)
async def get_personalized_recommendations(
    user_id: str,
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations to return"),
    include_recent: bool = Query(True, description="Whether to include recent books in calculation"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Lấy gợi ý sách cá nhân hóa cho người dùng dựa trên hybrid recommendation và loại bỏ sách đã đọc.
    
    Đây là endpoint chính cho việc gợi ý sách cá nhân hóa, sử dụng kết hợp nhiều phương pháp.
    """
    result = await recommendation_service.get_personalized_recommendations(
        user_id=user_id,
        limit=limit,
        include_recent=include_recent
    )
    
    if not result.get("success", False):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=result.get("error", "Personalized recommendation failed")
        )
    
    return result

@router.get("/external-search", response_model=ExternalBookRecommendationResponse)
async def get_recommendations_with_external_fallback(
    query: str = Query(..., description="Search query string"),
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations to return"),
    similarity_threshold: float = Query(0.6, ge=0, le=1, description="Similarity threshold for local results before using external APIs"),
    save_external: bool = Query(True, description="Whether to save books from external APIs to database"),
    recommendation_service: RecommendationService = Depends(get_recommendation_service)
):
    """
    Tìm kiếm sách dựa trên query, với fallback sang external APIs (Google Books, Open Library) 
    khi không tìm thấy kết quả có độ tương đồng cao trong database.
    
    - Nếu kết quả local có similarity >= threshold, trả về kết quả local
    - Nếu kết quả local có similarity < threshold, tìm kiếm từ external APIs
    - Có thể lựa chọn lưu sách từ external APIs vào database
    """
    result = await recommendation_service.get_recommendations_with_external_fallback(
        query=query,
        limit=limit,
        similarity_threshold=similarity_threshold,
        save_external=save_external
    )
    
    if not result.get("success", False) and result.get("error"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get("error", "External search recommendation failed")
        )
    
    return result
