from uuid import UUID
from fastapi import APIRouter, Depends
from typing import Dict
from sqlalchemy.orm import Session
from app.core.database import get_db_session
from app.models.event import EventCreate
from app.services.behavior_colab import batch_update_user_similarity, build_user_item_matrix
from app.api.dependencies import get_current_user
from app.services.event_service import EventService, get_event_service
from app.services.user_book_interaction import batch_update_scores, batch_update_scores_for_user, batch_update_scores_with_bm25, batch_update_scores_for_user_with_bm25
from app.services.enhanced_matrix import get_enhanced_matrix_builder
from app.services.advanced_als import get_advanced_als
from app.services.recommendation_postprocessor import get_recommendation_post_processor, get_recommendation_ranker
import asyncio
import os

router = APIRouter()

@router.post("/event-source", response_model=Dict)
async def create_event_source(
    event_source_data: EventCreate,
    current_user: dict = Depends(get_current_user),
    event_service: EventService = Depends(get_event_service),
    db: Session = Depends(get_db_session)
):
    """
    Create a new event source.
    """
    user_id = current_user.get("user_id")
    event_source_data.source  = user_id
    await event_service.create_event(event_source_data)
    asyncio.create_task(asyncio.to_thread(batch_update_scores_for_user, db, str(user_id)))
    return {"success": True, "message": "Event created successfully"}


@router.post("/batch-update-scores", response_model=Dict)
async def batch_update_scores_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores for a user.
    """
    batch_update_scores(db)
    return {"success": True, "message": "Scores updated successfully"}

# @router.post("/batch-update-scores/{user_id}", response_model=Dict)
# async def batch_update_scores_for_user_endpoint(
#     user_id: UUID,
#     db: Session = Depends(get_db_session)
# ):
#     """
#     Batch update scores for a user.
#     """
#     batch_update_scores_for_user(db, user_id)
#     return {"success": True, "message": "Scores updated successfully"}

# BM25 Enhanced endpoints
@router.post("/batch-update-scores-bm25", response_model=Dict)
async def batch_update_scores_bm25_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores using BM25 weighting for better diversity.
    """
    batch_update_scores_with_bm25(db)
    return {"success": True, "message": "Scores updated successfully with BM25 weighting"}


@router.post("/batch-update-scores-bm25/{user_id}", response_model=Dict)
async def batch_update_scores_for_user_bm25_endpoint(
    user_id: UUID,
    db: Session = Depends(get_db_session)
):
    """
    Batch update scores for a specific user using BM25 weighting.
    """
    batch_update_scores_for_user_with_bm25(db, user_id)
    return {"success": True, "message": f"Scores updated successfully for user {user_id} with BM25 weighting"}


@router.post("/build-enhanced-matrix", response_model=Dict)
async def build_enhanced_matrix_endpoint(
    use_bm25: bool = True,
    db: Session = Depends(get_db_session)
):
    """
    Build enhanced user-item matrix with BM25 scoring and temporal weighting.
    """
    matrix_builder = get_enhanced_matrix_builder()
    preference_matrix, confidence_matrix = matrix_builder.build_matrix(db, use_bm25=use_bm25)
    
    stats = matrix_builder.get_matrix_stats()
    
    # Save matrix for later use
    matrix_builder.save_matrix("data/enhanced_user_item_matrix.pkl")
    
    return {
        "success": True, 
        "message": "Enhanced user-item matrix built successfully",
        "stats": stats
    }


@router.get("/matrix-stats", response_model=Dict)
async def get_matrix_stats_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Get statistics about the current user-item matrix.
    """
    try:
        matrix_builder = get_enhanced_matrix_builder()
        matrix_builder.load_matrix("data/enhanced_user_item_matrix.pkl")
        stats = matrix_builder.get_matrix_stats()
        
        return {
            "success": True,
            "stats": stats
        }
    except FileNotFoundError:
        return {
            "success": False,
            "message": "Matrix not found. Please build matrix first using /build-enhanced-matrix"
        }


# Phase 2: Advanced ALS Endpoints
@router.post("/train-als-model", response_model=Dict)
async def train_als_model_endpoint(
    factors: int = 32,
    regularization: float = 0.05,
    alpha: float = 40.0,
    iterations: int = 15,
    db: Session = Depends(get_db_session)
):
    """
    Train Advanced ALS model with optimized parameters.
    """
    try:
        # Load enhanced matrix
        matrix_builder = get_enhanced_matrix_builder()
        matrix_builder.load_matrix("data/enhanced_user_item_matrix.pkl")
        
        # Initialize and train ALS model
        als_model = get_advanced_als(factors, regularization, alpha, iterations)
        als_model.load_matrix_from_enhanced_builder(matrix_builder)
        als_model.train(show_progress=True)
        
        # Save trained model
        als_model.save_model("data/trained_als_model.pkl")
        
        # Get model statistics
        model_stats = als_model.get_model_stats()
        
        return {
            "success": True,
            "message": "ALS model trained successfully",
            "model_stats": model_stats
        }
    
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to train ALS model: {str(e)}"
        }


@router.get("/recommend/{user_id}", response_model=Dict)
async def get_recommendations_endpoint(
    user_id: UUID,
    n_items: int = 10,
    enhance_diversity: bool = True,
    apply_business_rules: bool = True,
    min_rating: float = 3.0,
    db: Session = Depends(get_db_session)
):
    """
    Get personalized recommendations for a user using trained ALS model.
    """
    try:
        print(f"Getting recommendations for user: {user_id}")
        
        # Check if model file exists
        model_path = "data/trained_als_model.pkl"
        if not os.path.exists(model_path):
            return {
                "success": False,
                "message": "ALS model not found. Please train the model first using /train-als-model"
            }
        
        # Load trained ALS model
        als_model = get_advanced_als()
        als_model.load_model(model_path)
        
        # Debug model state
        print(f"Model loaded. Is trained: {als_model.is_trained}")
        print(f"User mappings available: {bool(als_model.user_to_idx)}")
        print(f"Item mappings available: {bool(als_model.item_to_idx)}")
        print(f"Matrix loaded: {als_model.user_item_matrix is not None}")
        
        # Check if mappings exist
        if not als_model.user_to_idx or not als_model.item_to_idx:
            return {
                "success": False,
                "message": "Model mappings not loaded properly. Please retrain the model."
            }
        
        # Check if user exists in model
        user_id_str = str(user_id)
        print(f"Looking for user: {user_id_str}")
        print(f"Available users: {list(als_model.user_to_idx.keys())[:5]}...")  # Show first 5
        
        if user_id_str not in als_model.user_to_idx:
            return {
                "success": False,
                "message": f"User {user_id} not found in trained model. Available users: {len(als_model.user_to_idx)}. User may need to have interactions first."
            }
        
        # Get base recommendations
        print(f"Getting recommendations from ALS model...")
        recommendations = als_model.recommend_for_user(
            user_id_str, 
            n_items=min(n_items * 2, 50)  # Get more items for post-processing
        )
        
        print(f"ALS returned {len(recommendations)} recommendations")
        
        if not recommendations:
            return {
                "success": False,
                "message": f"No recommendations found for user {user_id}. User may have interacted with all available items."
            }
        
        # Enhance with diversity and novelty (simplified for debugging)
        if enhance_diversity and len(recommendations) > n_items:
            print("Applying simple diversity (taking every other item)...")
            # Simple diversity: take every other item to avoid consecutive similar items
            diverse_recs = []
            for i, rec in enumerate(recommendations):
                if len(diverse_recs) >= n_items:
                    break
                diverse_recs.append(rec)
                if i % 2 == 0 and len(diverse_recs) < n_items:  # Skip some for diversity
                    continue
            recommendations = diverse_recs
        
        # Limit to requested number
        final_recommendations = recommendations[:n_items]
        
        return {
            "success": True,
            "user_id": str(user_id),
            "recommendations": [
                {"book_id": book_id, "score": float(score)}
                for book_id, score in final_recommendations
            ],
            "total_found": len(recommendations),
            "returned": len(final_recommendations),
            "model_info": {
                "n_users": len(als_model.user_to_idx),
                "n_items": len(als_model.item_to_idx),
                "matrix_loaded": als_model.user_item_matrix is not None
            }
        }
        
    except FileNotFoundError as e:
        return {
            "success": False,
            "message": f"Model file not found: {str(e)}"
        }
    except Exception as e:
        import traceback
        print(f"Full error traceback: {traceback.format_exc()}")
        return {
            "success": False,
            "message": f"Failed to get recommendations: {str(e)}"
        }


@router.get("/similar-items/{item_id}", response_model=Dict)
async def get_similar_items_endpoint(
    item_id: UUID,
    n_items: int = 10
):
    """
    Get items similar to a given item using trained ALS model.
    """
    try:
        als_model = get_advanced_als()
        als_model.load_model("data/trained_als_model.pkl")
        
        similar_items = als_model.get_similar_items(str(item_id), n_items)
        
        return {
            "success": True,
            "item_id": str(item_id),
            "similar_items": [
                {"book_id": book_id, "similarity": float(score)}
                for book_id, score in similar_items
            ]
        }
        
    except FileNotFoundError:
        return {
            "success": False,
            "message": "ALS model not found. Please train the model first."
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to get similar items: {str(e)}"
        }


@router.get("/model-stats", response_model=Dict)
async def get_model_stats_endpoint():
    """
    Get statistics about the trained ALS model.
    """
    try:
        als_model = get_advanced_als()
        als_model.load_model("data/trained_als_model.pkl")
        
        stats = als_model.get_model_stats()
        
        return {
            "success": True,
            "model_stats": stats
        }
        
    except FileNotFoundError:
        return {
            "success": False,
            "message": "ALS model not found. Please train the model first."
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to get model stats: {str(e)}"
        }


@router.get("/explain/{user_id}/{item_id}", response_model=Dict)
async def explain_recommendation_endpoint(
    user_id: UUID,
    item_id: UUID,
    db: Session = Depends(get_db_session)
):
    """
    Explain why an item was recommended to a user.
    """
    try:
        als_model = get_advanced_als()
        als_model.load_model("data/trained_als_model.pkl")
        
        explanation = als_model.explain_recommendation(str(user_id), str(item_id))
        
        # Get additional explanation from post-processor
        post_processor = get_recommendation_post_processor()
        enhanced_explanation = post_processor.generate_explanation(
            str(item_id), 
            explanation.get('predicted_score', 0.0),
            explanation.get('predicted_score', 0.0),  # Same for now
            db
        )
        
        return {
            "success": True,
            "als_explanation": explanation,
            "enhanced_explanation": enhanced_explanation
        }
        
    except FileNotFoundError:
        return {
            "success": False,
            "message": "ALS model not found. Please train the model first."
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to explain recommendation: {str(e)}"
        }


# Endpoint to build user-item matrix sau 1 thoi gian su dung
@router.post("/build-user-item-matrix", response_model=Dict)
async def build_user_item_matrix_endpoint(
    db: Session = Depends(get_db_session)
):
    """
    Build user item matrix.
    """
    batch_update_user_similarity(db)
    return {"success": True, "message": "User item matrix built successfully"}