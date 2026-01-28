"""
Post-processing and diversity enhancement for ALS recommendations
"""
import numpy as np
from typing import Dict, List, Tuple, Set
from collections import defaultdict, Counter
from sqlalchemy.orm import Session
from sqlalchemy import select, func
import random

from app.models.entity import Book, InteractionScore
from app.services.advanced_als import AdvancedALS


class RecommendationPostProcessor:
    def __init__(
        self,
        diversity_weight: float = 0.3,
        novelty_weight: float = 0.2,
        recency_weight: float = 0.1,
        max_items_per_author: int = 2,
        max_items_per_genre: int = 3
    ):
        """
        Initialize post-processor for recommendation enhancement
        
        Args:
            diversity_weight: Weight for diversity boost
            novelty_weight: Weight for novelty (long-tail) boost
            recency_weight: Weight for recency boost
            max_items_per_author: Maximum books per author in recommendations
            max_items_per_genre: Maximum books per genre in recommendations
        """
        self.diversity_weight = diversity_weight
        self.novelty_weight = novelty_weight
        self.recency_weight = recency_weight
        self.max_items_per_author = max_items_per_author
        self.max_items_per_genre = max_items_per_genre
    
    def get_book_metadata(self, session: Session) -> Dict[str, Dict]:
        """Get book metadata for diversity calculations"""
        try:
            books = session.execute(select(Book)).scalars().all()
            
            metadata = {}
            for book in books:
                if book is None:
                    continue
                
                # Safely get attributes with fallbacks
                book_id = str(book.id) if hasattr(book, 'id') and book.id else None
                if not book_id:
                    continue
                
                metadata[book_id] = {
                    'author': getattr(book, 'author', None) or 'Unknown',
                    'genre': getattr(book, 'genre', None) or getattr(book, 'category', None) or 'Unknown',
                    'published_year': getattr(book, 'published_year', None) or getattr(book, 'publication_year', None) or 0,
                    'title': getattr(book, 'title', None) or 'Unknown',
                    'rating': getattr(book, 'average_rating', None) or getattr(book, 'rating', None) or 0.0
                }
            
            print(f"Loaded metadata for {len(metadata)} books")
            return metadata
            
        except Exception as e:
            print(f"Error loading book metadata: {e}")
            return {}
    
    def calculate_popularity_scores(self, session: Session) -> Dict[str, float]:
        """Calculate popularity scores for all books (for novelty boost)"""
        result = session.execute(
            select(
                InteractionScore.book_id,
                func.count(InteractionScore.user_id).label('interaction_count'),
                func.avg(InteractionScore.score).label('avg_score')
            )
            .group_by(InteractionScore.book_id)
        ).all()
        
        # Normalize popularity scores (lower popularity = higher novelty)
        interaction_counts = [row.interaction_count for row in result]
        max_interactions = max(interaction_counts) if interaction_counts else 1
        
        popularity_scores = {}
        for row in result:
            book_id = str(row.book_id)
            # Invert popularity: less popular books get higher novelty scores
            novelty_score = 1.0 - (row.interaction_count / max_interactions)
            popularity_scores[book_id] = novelty_score
        
        return popularity_scores
    
    def calculate_recency_scores(self, book_metadata: Dict[str, Dict]) -> Dict[str, float]:
        """Calculate recency scores based on publication year"""
        current_year = 2025
        recency_scores = {}
        
        for book_id, metadata in book_metadata.items():
            pub_year = metadata.get('published_year', 0)
            if pub_year > 0:
                # Books published in last 5 years get boost
                years_old = current_year - pub_year
                recency_score = max(0, 1.0 - (years_old / 10.0))  # Decay over 10 years
            else:
                recency_score = 0.0
            
            recency_scores[book_id] = recency_score
        
        return recency_scores
    
    def apply_diversity_constraints(
        self,
        recommendations: List[Tuple[str, float]],
        book_metadata: Dict[str, Dict]
    ) -> List[Tuple[str, float]]:
        """Apply diversity constraints to recommendations"""
        filtered_recs = []
        author_count = defaultdict(int)
        genre_count = defaultdict(int)
        
        for book_id, score in recommendations:
            metadata = book_metadata.get(book_id, {})
            author = metadata.get('author', 'Unknown')
            genre = metadata.get('genre', 'Unknown')
            
            # Check constraints
            if (author_count[author] < self.max_items_per_author and 
                genre_count[genre] < self.max_items_per_genre):
                
                filtered_recs.append((book_id, score))
                author_count[author] += 1
                genre_count[genre] += 1
                
                # Stop if we have enough diverse recommendations
                if len(filtered_recs) >= len(recommendations):
                    break
        
        return filtered_recs
    
    def enhance_recommendations(
        self,
        recommendations: List[Tuple[str, float]],
        session: Session,
        apply_constraints: bool = True
    ) -> List[Tuple[str, float]]:
        """
        Enhance recommendations with diversity, novelty, and recency boosts
        
        Args:
            recommendations: Original ALS recommendations [(book_id, score)]
            session: Database session
            apply_constraints: Whether to apply diversity constraints
            
        Returns:
            Enhanced recommendations with adjusted scores
        """
        if not recommendations:
            return recommendations
        
        # Get metadata and scores
        book_metadata = self.get_book_metadata(session)
        popularity_scores = self.calculate_popularity_scores(session)
        recency_scores = self.calculate_recency_scores(book_metadata)
        
        enhanced_recs = []
        
        for book_id, als_score in recommendations:
            # Get enhancement factors
            novelty_boost = popularity_scores.get(book_id, 0.0) * self.novelty_weight
            recency_boost = recency_scores.get(book_id, 0.0) * self.recency_weight
            
            # Calculate diversity boost (intra-list diversity)
            diversity_boost = self._calculate_diversity_boost(
                book_id, enhanced_recs, book_metadata
            ) * self.diversity_weight
            
            # Combine scores
            enhanced_score = als_score + novelty_boost + recency_boost + diversity_boost
            enhanced_recs.append((book_id, enhanced_score))
        
        # Sort by enhanced score
        enhanced_recs.sort(key=lambda x: x[1], reverse=True)
        
        # Apply diversity constraints if requested
        if apply_constraints:
            enhanced_recs = self.apply_diversity_constraints(enhanced_recs, book_metadata)
        
        return enhanced_recs
    
    def _calculate_diversity_boost(
        self,
        book_id: str,
        current_recs: List[Tuple[str, float]],
        book_metadata: Dict[str, Dict]
    ) -> float:
        """Calculate diversity boost for a book based on current recommendations"""
        if not current_recs:
            return 0.0
        
        current_metadata = book_metadata.get(book_id, {})
        current_author = current_metadata.get('author', 'Unknown')
        current_genre = current_metadata.get('genre', 'Unknown')
        
        # Count similar items in current recommendations
        author_matches = 0
        genre_matches = 0
        
        for existing_book_id, _ in current_recs:
            existing_metadata = book_metadata.get(existing_book_id, {})
            if existing_metadata.get('author') == current_author:
                author_matches += 1
            if existing_metadata.get('genre') == current_genre:
                genre_matches += 1
        
        # Boost books that increase diversity (fewer matches)
        max_matches = len(current_recs)
        author_diversity = 1.0 - (author_matches / max_matches) if max_matches > 0 else 1.0
        genre_diversity = 1.0 - (genre_matches / max_matches) if max_matches > 0 else 1.0
        
        return (author_diversity + genre_diversity) / 2.0
    
    def generate_explanation(
        self,
        book_id: str,
        original_score: float,
        enhanced_score: float,
        session: Session
    ) -> Dict:
        """Generate explanation for why a book was recommended"""
        book_metadata = self.get_book_metadata(session)
        popularity_scores = self.calculate_popularity_scores(session)
        recency_scores = self.calculate_recency_scores(book_metadata)
        
        metadata = book_metadata.get(book_id, {})
        novelty_score = popularity_scores.get(book_id, 0.0)
        recency_score = recency_scores.get(book_id, 0.0)
        
        return {
            "book_id": book_id,
            "title": metadata.get('title', 'Unknown'),
            "author": metadata.get('author', 'Unknown'),
            "genre": metadata.get('genre', 'Unknown'),
            "scores": {
                "original_als_score": float(original_score),
                "enhanced_score": float(enhanced_score),
                "novelty_boost": float(novelty_score * self.novelty_weight),
                "recency_boost": float(recency_score * self.recency_weight)
            },
            "factors": {
                "is_popular": novelty_score < 0.5,
                "is_recent": recency_score > 0.5,
                "published_year": metadata.get('published_year', 0)
            }
        }


class RecommendationRanker:
    def __init__(self):
        """Initialize recommendation ranker for final scoring"""
        pass
    
    def rank_with_business_rules(
        self,
        recommendations: List[Tuple[str, float]],
        session: Session,
        user_id: str = None,
        min_rating: float = 3.0,
        exclude_languages: Set[str] = None
    ) -> List[Tuple[str, float]]:
        """
        Apply business rules and final ranking to recommendations
        
        Args:
            recommendations: Enhanced recommendations
            session: Database session
            user_id: User ID for personalization
            min_rating: Minimum book rating threshold
            exclude_languages: Languages to exclude
            
        Returns:
            Final ranked recommendations
        """
        if not recommendations:
            return recommendations
        
        try:
            # Get book details
            book_ids = [book_id for book_id, _ in recommendations]
            
            # Convert string UUIDs to UUID objects for database query
            from uuid import UUID
            uuid_book_ids = []
            for book_id in book_ids:
                try:
                    if isinstance(book_id, str):
                        uuid_book_ids.append(UUID(book_id))
                    else:
                        uuid_book_ids.append(book_id)
                except ValueError:
                    print(f"Invalid UUID: {book_id}")
                    continue
            
            if not uuid_book_ids:
                print("No valid book UUIDs found")
                return recommendations  # Return original if no valid UUIDs
            
            books = session.execute(
                select(Book).where(Book.id.in_(uuid_book_ids))
            ).scalars().all()
            
            book_details = {}
            for book in books:
                if book and hasattr(book, 'id') and book.id:
                    book_details[str(book.id)] = book
            
            print(f"Found {len(book_details)} books in database for {len(book_ids)} requested")
            
            # Apply business rules
            filtered_recs = []
            for book_id, score in recommendations:
                book = book_details.get(book_id)
                if not book:
                    # If book not found in DB, keep it with lower priority
                    filtered_recs.append((book_id, score * 0.5))
                    continue
                
                # Apply rating filter
                book_rating = getattr(book, 'average_rating', None) or getattr(book, 'rating', None) or 0.0
                if book_rating < min_rating:
                    continue
                
                # Apply language filter
                book_language = getattr(book, 'language', None) or 'en'
                if exclude_languages and book_language in exclude_languages:
                    continue
                
                # Book passes all filters
                filtered_recs.append((book_id, score))
            
            print(f"After business rules: {len(filtered_recs)} recommendations remain")
            return filtered_recs
            
        except Exception as e:
            print(f"Error in business rules: {e}")
            # Return original recommendations if business rules fail
            return recommendations


def get_recommendation_post_processor() -> RecommendationPostProcessor:
    """Factory function to get recommendation post-processor"""
    return RecommendationPostProcessor()


def get_recommendation_ranker() -> RecommendationRanker:
    """Factory function to get recommendation ranker"""
    return RecommendationRanker()