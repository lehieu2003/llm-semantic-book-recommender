from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import Dict, Optional

from app.services.rating_service import RatingService, get_rating_service
from app.schemas.rating import RatingCreate, BookRatingsResponse, UserRatingResponse
from app.api.dependencies import get_current_user

router = APIRouter()


@router.post("/rate", response_model=Dict)
async def rate_a_book(
    rating_data: RatingCreate,
    current_user: dict = Depends(get_current_user),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Rate a book.
    
    The user_id is automatically extracted from the authentication token.
    
    Example request body:
    ```json
    {
        "isbn13": "9780123456789",
        "rating": 4.5,
        "rating_source": "user"
    }
    ```
    """
    user_id = current_user.get("user_id")
    result = await rating_service.rate_book(
        user_id=user_id,
        isbn13=rating_data.isbn13,
        rating=rating_data.rating,
        rating_source=rating_data.rating_source or "user"
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.get("/book/{isbn13}", response_model=Dict)
async def get_ratings_by_book(
    isbn13: str = Path(..., description="Book ISBN-13"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of ratings to return"),
    offset: int = Query(0, ge=0, description="Number of ratings to skip"),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Get all ratings for a specific book.
    
    Returns ratings with pagination support, along with average rating, total count,
    and user details (username, avatar, email).
    """
    result = await rating_service.get_book_ratings_with_user_details(
        isbn13=isbn13,
        limit=limit,
        offset=offset
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.get("/my-rating/{isbn13}", response_model=Dict)
async def get_my_rating(
    isbn13: str = Path(..., description="Book ISBN-13"),
    rating_source: str = Query("user", description="Source of the rating"),
    current_user: dict = Depends(get_current_user),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Get the current user's rating for a specific book.
    
    The user_id is automatically extracted from the authentication token.
    """
    user_id = current_user.get("user_id")
    result = await rating_service.get_user_rating(
        user_id=user_id,
        isbn13=isbn13,
        rating_source=rating_source
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.get("/my-ratings", response_model=Dict)
async def get_my_ratings(
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of ratings to return"),
    offset: int = Query(0, ge=0, description="Number of ratings to skip"),
    current_user: dict = Depends(get_current_user),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Get all ratings by the current user.
    
    The user_id is automatically extracted from the authentication token.
    Returns ratings with book information and pagination support.
    """
    user_id = current_user.get("user_id")
    result = await rating_service.get_user_ratings(
        user_id=user_id,
        limit=limit,
        offset=offset
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.put("/rate/{isbn13}", response_model=Dict)
async def update_book_rating(
    isbn13: str = Path(..., description="Book ISBN-13"),
    rating: float = Body(..., ge=1.0, le=5.0, embed=True, description="Rating from 1.0 to 5.0"),
    rating_source: str = Query("user", description="Source of the rating"),
    current_user: dict = Depends(get_current_user),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Update a book rating.
    
    Alternative endpoint that accepts the ISBN13 in the URL path and rating in the body.
    
    Example request body:
    ```json
    {
        "rating": 4.0
    }
    ```
    """
    user_id = current_user.get("user_id")
    result = await rating_service.rate_book(
        user_id=user_id,
        isbn13=isbn13,
        rating=rating,
        rating_source=rating_source
    )
    
    if not result["success"]:
        if result.get("error") == "Book not found":
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result


@router.delete("/rating/{isbn13}", response_model=Dict)
async def delete_book_rating(
    isbn13: str = Path(..., description="Book ISBN-13"),
    rating_source: str = Query("user", description="Source of the rating"),
    current_user: dict = Depends(get_current_user),
    rating_service: RatingService = Depends(get_rating_service)
):
    """
    Delete a user's rating for a book.
    
    The user_id is automatically extracted from the authentication token.
    """
    user_id = current_user.get("user_id")
    result = await rating_service.delete_rating(
        user_id=user_id,
        isbn13=isbn13,
        rating_source=rating_source
    )
    
    if not result["success"]:
        if result.get("error") == "Rating not found":
            raise HTTPException(status_code=404, detail="Rating not found")
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result
