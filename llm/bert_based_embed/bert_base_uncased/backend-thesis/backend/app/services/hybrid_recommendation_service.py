from typing import List, Dict, Any, Optional
import logging
from datetime import datetime
from app.core.database import get_db_connection
from app.schemas.book import Book
from app.schemas.recommendation import HybridRecommendationResponse, BookRecommendationItem
from app.services.content_based_service import get_content_based_service
from app.services.collaborative_service import get_collaborative_service
from app.services.semantic_service import get_semantic_service

logger = logging.getLogger(__name__)

class HybridRecommendationService:
    """
    Service for hybrid book recommendations using multiple recommendation approaches.
    Combines content-based, collaborative filtering, and semantic search.
    """
    
    def __init__(self):
        """Initialize the hybrid recommendation service."""
        self.content_based_service = None
        self.collaborative_service = None
        self.semantic_service = None
    
    async def _init_services(self):
        """Initialize all required services."""
        if not self.content_based_service:
            self.content_based_service = get_content_based_service()
        
        if not self.collaborative_service:
            self.collaborative_service = get_collaborative_service()
        
        if not self.semantic_service:
            self.semantic_service = get_semantic_service()
    
    async def get_hybrid_recommendations_for_book(
        self, 
        isbn13: str, 
        limit: int = 10,
        content_weight: float = 1.0,
        collaborative_weight: float = 1.0,
        emotion_weight: float = 0.5
    ) -> HybridRecommendationResponse:
        """
        Get hybrid recommendations for a specific book by combining multiple approaches.
        
        Args:
            isbn13: The ISBN13 of the book
            limit: Maximum number of recommendations to return
            content_weight: Weight for content-based recommendations
            collaborative_weight: Weight for collaborative recommendations
            emotion_weight: Weight for emotion-based matching
            
        Returns:
            HybridRecommendationResponse with combined recommendations
        """
        try:
            await self._init_services()
            
            # Get book details
            conn = await get_db_connection()
            query = """
                SELECT isbn13, title, authors, thumbnail, description
                FROM books
                WHERE isbn13 = $1
            """
            book_details = await conn.fetchrow(query, isbn13)
            
            if not book_details:
                logger.warning(f"Book with ISBN13 {isbn13} not found")
                return HybridRecommendationResponse(
                    success=False,
                    error="Book not found",
                    query_book=None,
                    similar_books=[]
                )
            
            query_book = {
                "isbn13": book_details['isbn13'],
                "title": book_details['title'],
                "authors": book_details['authors'],
                "thumbnail": book_details['thumbnail'],
                "description": book_details['description']
            }
            
            # Get twice as many recommendations from each source to ensure we have enough options
            expanded_limit = limit * 2
            
            # Get content-based recommendations
            content_based_recs = await self.content_based_service.get_similar_books(
                isbn13=isbn13,
                limit=expanded_limit,
                author_weight=1.0,
                category_weight=2.0,
                emotion_weight=emotion_weight * 2  # Emphasize emotions if that's important
            )
            
            # Get collaborative recommendations
            collaborative_recs = await self.collaborative_service.get_item_based_recommendations(
                isbn13=isbn13,
                limit=expanded_limit
            )
            
            # Create a unified dictionary of all recommendations
            all_recommendations = {}
            
            # Add content-based recommendations
            for item in content_based_recs:
                if item['isbn13'] not in all_recommendations:
                    all_recommendations[item['isbn13']] = {
                        "isbn13": item['isbn13'],
                        "title": item['title'],
                        "authors": item['authors'],
                        "thumbnail": item['thumbnail'],
                        "content_score": item['similarity'] * content_weight,
                        "collaborative_score": 0,
                        "feature_scores": item.get('feature_scores', {})
                    }
                else:
                    all_recommendations[item['isbn13']]['content_score'] = item['similarity'] * content_weight
                    all_recommendations[item['isbn13']]['feature_scores'] = item.get('feature_scores', {})
            
            # Add collaborative recommendations
            for item in collaborative_recs:
                if item['isbn13'] not in all_recommendations:
                    all_recommendations[item['isbn13']] = {
                        "isbn13": item['isbn13'],
                        "title": item['title'],
                        "authors": item['authors'],
                        "thumbnail": item['thumbnail'],
                        "content_score": 0,
                        "collaborative_score": item['similarity'] * collaborative_weight
                    }
                else:
                    all_recommendations[item['isbn13']]['collaborative_score'] = item['similarity'] * collaborative_weight
            
            # Calculate combined score for each recommendation
            for isbn13, data in all_recommendations.items():
                total_score = data['content_score'] + data['collaborative_score']
                score_count = (data['content_score'] > 0) + (data['collaborative_score'] > 0)
                
                # If we have both types of scores, average them; otherwise, use what we have
                if score_count > 0:
                    total_score = total_score / score_count
                
                data['similarity_score'] = total_score
            
            # Convert to list, sort by combined score, and take top results
            recommendations_list = list(all_recommendations.values())
            recommendations_list.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            # Create recommendation items
            recommendation_items = []
            for item in recommendations_list[:limit]:
                recommendation_items.append(BookRecommendationItem(
                    isbn13=item['isbn13'],
                    title=item['title'],
                    author=item['authors'],
                    image_url=item['thumbnail'],
                    similarity_score=item['similarity_score'],
                    source="hybrid",
                    content_score=item['content_score'],
                    collaborative_score=item['collaborative_score'],
                    is_content_based=item['content_score'] > 0,
                    is_collaborative=item['collaborative_score'] > 0,
                    emotion_score=item.get('feature_scores', {}).get('emotion_similarity', 0)
                ))
            
            return HybridRecommendationResponse(
                success=True,
                query_book=query_book,
                similar_books=recommendation_items
            )
        
        except Exception as e:
            logger.error(f"Error getting hybrid recommendations for book: {str(e)}")
            return HybridRecommendationResponse(
                success=False,
                error=f"Error: {str(e)}",
                similar_books=[]
            )
    
    async def get_personalized_hybrid_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        content_weight: float = 1.0,
        collaborative_weight: float = 1.5,  # Slightly favor collaborative for personalized recs
        semantic_weight: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Get personalized recommendations using a hybrid approach.
        
        Args:
            user_id: The ID of the user
            limit: Maximum number of recommendations to return
            content_weight: Weight for content-based recommendations
            collaborative_weight: Weight for collaborative recommendations
            semantic_weight: Weight for semantic recommendations
            
        Returns:
            List of recommended books with combined scores
        """
        try:
            await self._init_services()
            
            # Expanded limit for individual recommendation methods
            expanded_limit = limit * 2
            
            # Get content-based personalized recommendations
            content_based_recs = await self.content_based_service.get_personalized_recommendations(
                user_id=user_id,
                limit=expanded_limit,
                author_weight=1.0,
                category_weight=2.0,
                emotion_weight=1.0
            )
            
            # Get collaborative (user-based) recommendations
            collaborative_recs = await self.collaborative_service.get_user_based_recommendations(
                user_id=user_id,
                limit=expanded_limit
            )
            
            # Create a unified dictionary of all recommendations
            all_recommendations = {}
            
            # Add content-based recommendations
            for item in content_based_recs:
                if item['isbn13'] not in all_recommendations:
                    all_recommendations[item['isbn13']] = {
                        "isbn13": item['isbn13'],
                        "title": item['title'],
                        "authors": item['authors'],
                        "thumbnail": item['thumbnail'],
                        "description": item.get('description', ''),
                        "content_score": item['similarity'] * content_weight,
                        "collaborative_score": 0,
                        "semantic_score": 0,
                        "feature_scores": item.get('feature_scores', {})
                    }
                else:
                    all_recommendations[item['isbn13']]['content_score'] = item['similarity'] * content_weight
            
            # Add collaborative recommendations
            for item in collaborative_recs:
                if item['isbn13'] not in all_recommendations:
                    all_recommendations[item['isbn13']] = {
                        "isbn13": item['isbn13'],
                        "title": item['title'],
                        "authors": item['authors'],
                        "thumbnail": item['thumbnail'],
                        "description": item.get('description', ''),
                        "content_score": 0,
                        "collaborative_score": item['similarity'] * collaborative_weight,
                        "semantic_score": 0
                    }
                else:
                    all_recommendations[item['isbn13']]['collaborative_score'] = item['similarity'] * collaborative_weight
            
            # Get user's reading preferences for semantic search
            conn = await get_db_connection()
            query = """
                SELECT b.title, b.authors, b.categories
                FROM ratings r
                JOIN books b ON r.isbn13 = b.isbn13
                WHERE r.user_id = $1 AND r.rating >= 4.0
                ORDER BY r.rating DESC
                LIMIT 5
            """
            
            top_books = await conn.fetch(query, user_id)
            
            if top_books:
                # Create a query based on user's preferences
                preference_query = "Books similar to "
                for i, book in enumerate(top_books):
                    if i > 0:
                        preference_query += " and "
                    preference_query += f"{book['title']} by {book['authors']}"
                    if book['categories']:
                        preference_query += f" in {book['categories']}"
                
                # Get semantic recommendations
                semantic_recs = await self.semantic_service.semantic_search(
                    query=preference_query,
                    limit=expanded_limit,
                    threshold=0.3
                )
                
                # Add semantic recommendations
                for item in semantic_recs:
                    isbn13 = item['isbn13']
                    if isbn13 not in all_recommendations:
                        all_recommendations[isbn13] = {
                            "isbn13": isbn13,
                            "title": item['title'],
                            "authors": item['authors'],
                            "thumbnail": item['thumbnail'],
                            "description": item.get('description', ''),
                            "content_score": 0,
                            "collaborative_score": 0,
                            "semantic_score": item['similarity'] * semantic_weight
                        }
                    else:
                        all_recommendations[isbn13]['semantic_score'] = item['similarity'] * semantic_weight
            
            # Calculate combined score for each recommendation
            for isbn13, data in all_recommendations.items():
                content = data['content_score']
                collab = data['collaborative_score']
                semantic = data['semantic_score']
                
                # Count how many methods contributed to this recommendation
                score_count = (content > 0) + (collab > 0) + (semantic > 0)
                
                # Calculate total score - if item is recommended by multiple methods, it gets a boost
                total_score = content + collab + semantic
                if score_count > 0:
                    # Average score plus a bonus for items recommended by multiple methods
                    avg_score = total_score / score_count
                    boost = (score_count - 1) * 0.1  # 10% boost for each additional recommendation source
                    total_score = avg_score * (1 + boost)
                
                data['similarity_score'] = total_score
            
            # Convert to list, sort by combined score, and take top results
            recommendations_list = list(all_recommendations.values())
            recommendations_list.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            return recommendations_list[:limit]
            
        except Exception as e:
            logger.error(f"Error getting personalized hybrid recommendations: {str(e)}")
            return []

# Factory function for dependency injection
_hybrid_service = None

def get_hybrid_recommendation_service() -> HybridRecommendationService:
    """Get or create a HybridRecommendationService instance."""
    global _hybrid_service
    if _hybrid_service is None:
        _hybrid_service = HybridRecommendationService()
    return _hybrid_service