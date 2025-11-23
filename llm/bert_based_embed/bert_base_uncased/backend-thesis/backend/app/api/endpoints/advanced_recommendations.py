from fastapi import APIRouter, Depends, Query, HTTPException, Path
from typing import Optional, List
import re

from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.database import get_db_session
from app.models.entity import Book
from app.schemas.recommendation import (
    ContentBasedResponse,
    CollaborativeResponse,
    HybridRecommendationResponse,
    BookRecommendationItem
)
from app.services.behavior_colab import get_books_from_similar_users, get_similar_users_from_db
from app.services.content_based_service import ContentBasedFilteringService, get_content_based_service
from app.services.collaborative_service import CollaborativeFilteringService, get_collaborative_service
from app.services.hybrid_recommendation_service import HybridRecommendationService, get_hybrid_recommendation_service
from app.api.dependencies import get_current_user
from app.schemas.user import User
from uuid import UUID

from app.services.user_book_interaction import average_embedding, get_similar_books, get_top_books_for_user, get_top_books_for_user_with_embedding

def validate_isbn13(isbn13: str) -> str:
    """Validate ISBN13 format."""
    if not re.match(r'^\d{13}$', isbn13):
        raise HTTPException(status_code=400, detail="Invalid ISBN13 format. Must be 13 digits.")
    return isbn13

router = APIRouter()

@router.get("/content-based/book/{isbn13}", response_model=ContentBasedResponse)
async def get_content_based_recommendations(
    isbn13: str = Path(..., description="The ISBN13 of the book"),
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    author_weight: float = Query(1.0, ge=0, le=5, description="Weight for author similarity"),
    category_weight: float = Query(2.0, ge=0, le=5, description="Weight for category similarity"),
    emotion_weight: float = Query(3.0, ge=0, le=5, description="Weight for emotional content similarity"),
    content_service: ContentBasedFilteringService = Depends(get_content_based_service)
):
    """
    Get content-based book recommendations similar to a specific book.
    """
    # Validate ISBN13 format
    validated_isbn13 = validate_isbn13(isbn13)
    
    # Get book details
    similar_books = await content_service.get_similar_books(
        isbn13=validated_isbn13,
        limit=limit,
        author_weight=author_weight,
        category_weight=category_weight,
        emotion_weight=emotion_weight
    )
    
    if not similar_books:
        return ContentBasedResponse(
            success=False,
            error="No recommendations found or book does not exist",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in similar_books:
        # Chuyển đổi chuỗi categories thành danh sách nếu có
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
        
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book['thumbnail'],
            categories=categories_list,
            rating=book.get('average_rating', None),
            similarity_score=book['similarity'],
            source="content-based",
            is_content_based=True,
            feature_scores=book.get('feature_scores', {})
        ))
    
    return ContentBasedResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/content-based/user", response_model=ContentBasedResponse)
async def get_content_based_user_recommendations(
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),

    content_service: ContentBasedFilteringService = Depends(get_content_based_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get content-based book recommendations based on user's reading history.
    """
    recommendations = await content_service.get_personalized_recommendations(
        user_id=str(current_user['user_id']),
        limit=limit,
    )
    
    if not recommendations:
        return ContentBasedResponse(
            success=False,
            error="No recommendations found or insufficient user history",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in recommendations:
        # Convert categories string to list if present
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
        
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book.get('thumbnail'),
            categories=categories_list,
            rating=book.get('average_rating'),
            similarity_score=book['score'],
            source="content-based-user",
            is_content_based=True,
        ))
    
    return ContentBasedResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/collaborative/item/{isbn13}", response_model=CollaborativeResponse)
async def get_item_collaborative_recommendations(
    isbn13: str = Path(..., description="The ISBN13 of the book"),
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service)
):
    """
    Get item-based collaborative filtering recommendations for a specific book.
    """
    # Validate ISBN13 format
    validated_isbn13 = validate_isbn13(isbn13)
    
    # Get item-based recommendations
    recommendations = await collaborative_service.get_item_based_recommendations(
        isbn13=validated_isbn13,
        limit=limit
    )
    
    if not recommendations:
        return CollaborativeResponse(
            success=False,
            error="No recommendations found or book does not exist",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in recommendations:
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
            
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book['thumbnail'],
            categories=categories_list,
            rating=book.get('average_rating'),
            similarity_score=book['similarity'],
            source="item-collaborative",
            is_collaborative=True
        ))
    
    return CollaborativeResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/collaborative/user", response_model=CollaborativeResponse)
async def get_user_collaborative_recommendations(
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get user-based collaborative filtering recommendations.
    """
    # Get user-based recommendations
    recommendations = await collaborative_service.get_user_based_recommendations(
        user_id=str(current_user['user_id']),
        limit=limit
    )
    
    if not recommendations:
        return CollaborativeResponse(
            success=False,
            error="No recommendations found or insufficient user data",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in recommendations:
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
            
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book['thumbnail'],
            categories=categories_list,
            rating=book.get('average_rating'),
            similarity_score=book['similarity'],
            source="user-collaborative",
            is_collaborative=True
        ))
    
    return CollaborativeResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/hybrid/book/{isbn13}", response_model=HybridRecommendationResponse)
async def get_hybrid_book_recommendations(
    isbn13: str = Path(..., description="The ISBN13 of the book"),
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    content_weight: float = Query(1.0, ge=0, le=5, description="Weight for content-based recommendations"),
    collaborative_weight: float = Query(1.0, ge=0, le=5, description="Weight for collaborative recommendations"),
    emotion_weight: float = Query(0.5, ge=0, le=5, description="Weight for emotion-based matching"),
    hybrid_service: HybridRecommendationService = Depends(get_hybrid_recommendation_service)
):
    """
    Get hybrid recommendations for a specific book combining multiple approaches.
    """
    # Validate ISBN13 format
    validated_isbn13 = validate_isbn13(isbn13)
    
    return await hybrid_service.get_hybrid_recommendations_for_book(
        isbn13=validated_isbn13,
        limit=limit,
        content_weight=content_weight,
        collaborative_weight=collaborative_weight,
        emotion_weight=emotion_weight
    )

@router.get("/hybrid/user", response_model=HybridRecommendationResponse)
async def get_hybrid_user_recommendations(
    limit: int = Query(10, ge=1, le=50, description="Number of recommendations"),
    content_weight: float = Query(1.0, ge=0, le=5, description="Weight for content-based recommendations"),
    collaborative_weight: float = Query(1.5, ge=0, le=5, description="Weight for collaborative recommendations"),
    semantic_weight: float = Query(0.5, ge=0, le=5, description="Weight for semantic recommendations"),
    hybrid_service: HybridRecommendationService = Depends(get_hybrid_recommendation_service),
    current_user: User = Depends(get_current_user)
):
    """
    Get personalized hybrid recommendations for the current user.
    """
    recommendations = await hybrid_service.get_personalized_hybrid_recommendations(
        user_id=str(current_user['user_id']),
        limit=limit,
        content_weight=content_weight,
        collaborative_weight=collaborative_weight,
        semantic_weight=semantic_weight
    )
    
    if not recommendations:
        return HybridRecommendationResponse(
            success=False,
            error="No recommendations found or insufficient user data",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in recommendations:
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
            
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book['thumbnail'],
            categories=categories_list,
            rating=book.get('average_rating'),
            similarity_score=book['similarity_score'],
            source="hybrid-personalized",
            content_score=book['content_score'],
            collaborative_score=book['collaborative_score'],
            is_content_based=book['content_score'] > 0,
            is_collaborative=book['collaborative_score'] > 0
        ))
    
    return HybridRecommendationResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/popular", response_model=CollaborativeResponse)
async def get_popular_books(
    limit: int = Query(10, ge=1, le=50, description="Number of popular books to return"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service)
):
    """
    Get popular books based on user ratings.
    """
    popular_books = await collaborative_service.get_popular_books(limit=limit)
    
    if not popular_books:
        return CollaborativeResponse(
            success=False,
            error="No popular books found",
            similar_books=[]
        )
    
    # Convert to BookRecommendationItem list
    recommendation_items = []
    for book in popular_books:
        categories_list = None
        if book.get('categories'):
            categories_list = [cat.strip() for cat in book['categories'].split(',')]
            
        recommendation_items.append(BookRecommendationItem(
            isbn13=book['isbn13'],
            title=book['title'],
            author=book['authors'],
            image_url=book['thumbnail'],
            categories=categories_list,
            rating=book['average_rating'],
            similarity_score=book['average_rating'] / 5.0,  # Normalize to 0-1 range
            source="popular"
        ))
    
    return CollaborativeResponse(
        success=True,
        similar_books=recommendation_items
    )

@router.get("/debug/rating-matrix")
async def get_rating_matrix(
    max_users: int = Query(10, ge=1, le=50, description="Maximum number of users to include"),
    max_items: int = Query(10, ge=1, le=50, description="Maximum number of items to include"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user)
):
    """
    Debug endpoint to log the user-item rating matrix for visualization.
    Requires authentication.
    """
    await collaborative_service.log_user_item_matrix(max_users=max_users, max_items=max_items)
    return {"message": "Rating matrix logged. Check server logs for details."}


@router.get("/recent-behavior", response_model=List[dict]) 
async def get_recent_behavior(
    limit: int = Query(10, ge=1, le=50, description="Number of recent behavior to return"),
    collaborative_service: CollaborativeFilteringService = Depends(get_collaborative_service),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db_session)
):
    """
    Get recent behavior for a user.
    """
    top_books = get_top_books_for_user_with_embedding(db, str(current_user['user_id']), limit)
    ids = [b.isbn13 for b in top_books]
    embeddings = [b.embedding for b in top_books]
    avg = average_embedding(top_books)
    similar_books = get_similar_books(db, avg, limit)
    # todo: filter out books that are already in the top books
    return similar_books

@router.get("/similar-behavior", response_model=List[dict])
# todo: fix cold start issue
async def get_similar_behavior(
    user_id: UUID,
    limit: int = Query(10, ge=1, le=50, description="Number of similar behavior to return"),
    db: Session = Depends(get_db_session)
):
    """
    Get similar behavior for a user.
    """
    similar_users = get_similar_users_from_db(db, user_id, top_k=20)
    if not similar_users:
        print(f"No similar users found for {user_id}")
        return []
    recommended_books = get_books_from_similar_users(
        db,
        similar_users,
        user_id,
        min_score=5.0
    )
    if not recommended_books:
        print("No recommendations from similar users")
        return []

    top_book_ids = [book_id for book_id, _ in recommended_books[:limit]]
    books = db.execute(
        select(Book)
        .where(Book.isbn13.in_(top_book_ids))
    ).scalars().all()
    book_map = {str(b.isbn13): b for b in books}
    results = []
    for book_id, score in recommended_books[:limit]:
        if book_id in book_map:
            book = book_map[book_id]
            results.append({
                "isbn13": book.isbn13,
                "title": book.title,
                "authors": book.authors,
                "thumbnail": book.thumbnail,
                "categories": book.categories,
                "average_rating": book.average_rating,
                "recommendation_score": round(score, 2),
                "recommendation_type": "collaborative"
            })
    
    return results