"""
BM25 scoring implementation for user-item interactions
"""
import math
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models.entity import EventStore, InteractionScore, Book
from uuid import UUID


class BM25Scorer:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        """
        Initialize BM25 scorer with parameters
        
        Args:
            k1: Controls term frequency saturation point (default: 1.5)
            b: Controls how much document length normalizes scores (default: 0.75)
        """
        self.k1 = k1
        self.b = b
    
    def calculate_user_interaction_stats(self, session: Session) -> Tuple[Dict[str, int], float]:
        """
        Calculate user interaction statistics needed for BM25
        
        Returns:
            Tuple of (user_interaction_counts, avg_user_interactions)
        """
        # Get interaction counts per user
        result = session.execute(
            select(
                InteractionScore.user_id,
                func.count(InteractionScore.book_id).label('interaction_count')
            )
            .group_by(InteractionScore.user_id)
        ).all()
        
        user_counts = {str(row.user_id): row.interaction_count for row in result}
        avg_interactions = sum(user_counts.values()) / len(user_counts) if user_counts else 0.0
        
        return user_counts, avg_interactions
    
    def calculate_book_popularity_stats(self, session: Session) -> Tuple[Dict[str, int], int]:
        """
        Calculate book popularity statistics (how many users interacted with each book)
        
        Returns:
            Tuple of (book_user_counts, total_users)
        """
        result = session.execute(
            select(
                InteractionScore.book_id,
                func.count(InteractionScore.user_id).label('user_count')
            )
            .group_by(InteractionScore.book_id)
        ).all()
        
        book_counts = {str(row.book_id): row.user_count for row in result}
        total_users = session.execute(
            select(func.count(func.distinct(InteractionScore.user_id)))
        ).scalar() or 1
        
        return book_counts, total_users
    
    def calculate_bm25_weight(
        self, 
        interaction_score: float,
        user_interaction_count: int,
        avg_user_interactions: float,
        book_user_count: int,
        total_users: int
    ) -> float:
        """
        Calculate BM25 weight for a user-item interaction
        
        Args:
            interaction_score: Raw interaction score (term frequency analog)
            user_interaction_count: Number of books this user has interacted with
            avg_user_interactions: Average number of interactions per user
            book_user_count: Number of users who interacted with this book
            total_users: Total number of users in system
            
        Returns:
            BM25 weighted score
        """
        # IDF component - books interacted with by fewer users get higher weight
        idf = math.log((total_users - book_user_count + 0.5) / (book_user_count + 0.5))
        
        # TF component with saturation and length normalization
        tf_component = (interaction_score * (self.k1 + 1)) / (
            interaction_score + self.k1 * (
                1 - self.b + self.b * (user_interaction_count / avg_user_interactions)
            )
        )
        
        return max(0, idf * tf_component)
    
    def apply_temporal_decay(self, score: float, days_since_interaction: int) -> float:
        """
        Apply temporal decay to interaction scores
        
        Args:
            score: Original BM25 score
            days_since_interaction: Days since last interaction
            
        Returns:
            Time-decayed score
        """
        # Decay factor: score reduces by half every 30 days
        decay_rate = 0.023  # ln(2)/30
        decay_factor = math.exp(-decay_rate * days_since_interaction)
        return score * decay_factor
    
    def batch_calculate_bm25_scores(self, session: Session) -> List[Tuple[str, str, float, datetime]]:
        """
        Calculate BM25 scores for all user-item interactions
        
        Returns:
            List of (user_id, book_id, bm25_score, timestamp) tuples
        """
        # Get statistics with debug info
        try:
            user_result = self.calculate_user_interaction_stats(session)
            print(f"User stats result: {type(user_result)}, length: {len(user_result) if hasattr(user_result, '__len__') else 'no len'}")
            user_counts, avg_interactions = user_result
            
            book_result = self.calculate_book_popularity_stats(session)
            print(f"Book stats result: {type(book_result)}, length: {len(book_result) if hasattr(book_result, '__len__') else 'no len'}")
            book_counts, total_users = book_result
        except Exception as e:
            print(f"Error in statistics calculation: {e}")
            raise
        
        # Get all current interaction scores
        interactions = session.execute(
            select(InteractionScore)
        ).scalars().all()
        
        bm25_scores = []
        now = datetime.now()
        
        for interaction in interactions:
            user_id_str = str(interaction.user_id)
            book_id_str = str(interaction.book_id)
            
            user_interaction_count = user_counts.get(user_id_str, 1)
            book_user_count = book_counts.get(book_id_str, 1)
            
            # Calculate BM25 score
            bm25_score = self.calculate_bm25_weight(
                interaction.score,
                user_interaction_count,
                avg_interactions,
                book_user_count,
                total_users
            )
            
            # Apply temporal decay if updated_at is available
            if interaction.updated_at:
                days_since = (now - interaction.updated_at).days
                bm25_score = self.apply_temporal_decay(bm25_score, days_since)
            
            bm25_scores.append((user_id_str, book_id_str, bm25_score, now))
        
        return bm25_scores


def get_bm25_scorer() -> BM25Scorer:
    """Factory function to get BM25 scorer instance"""
    return BM25Scorer()