"""
Temporal weighting and confidence scoring utilities
"""
import math
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models.entity import EventStore, InteractionScore


class TemporalWeighting:
    def __init__(self, half_life_days: int = 30):
        """
        Initialize temporal weighting with exponential decay
        
        Args:
            half_life_days: Number of days for score to decay to half value
        """
        self.half_life_days = half_life_days
        self.decay_rate = math.log(2) / half_life_days
    
    def apply_decay(self, score: float, days_elapsed: int) -> float:
        """
        Apply exponential decay to score based on time elapsed
        
        Args:
            score: Original score
            days_elapsed: Days since interaction
            
        Returns:
            Time-decayed score
        """
        decay_factor = math.exp(-self.decay_rate * days_elapsed)
        return score * decay_factor
    
    def apply_recency_boost(self, score: float, days_elapsed: int, boost_window: int = 7) -> float:
        """
        Apply recency boost for very recent interactions
        
        Args:
            score: Original score
            days_elapsed: Days since interaction
            boost_window: Days to apply boost (default: 7 days)
            
        Returns:
            Boosted score if within window, otherwise original score
        """
        if days_elapsed <= boost_window:
            # Linear boost from 1.5x (today) to 1.0x (boost_window days ago)
            boost_factor = 1.5 - (0.5 * days_elapsed / boost_window)
            return score * boost_factor
        return score


class ConfidenceScoring:
    def __init__(self, alpha: float = 40.0, min_confidence: float = 1.0):
        """
        Initialize confidence scoring for implicit feedback
        
        Args:
            alpha: Scaling factor for confidence calculation
            min_confidence: Minimum confidence value
        """
        self.alpha = alpha
        self.min_confidence = min_confidence
    
    def calculate_confidence(self, interaction_score: float, max_score: float = 100.0) -> float:
        """
        Calculate confidence score using the formula: confidence = 1 + alpha * normalized_score
        
        Args:
            interaction_score: Raw interaction score
            max_score: Maximum possible score for normalization
            
        Returns:
            Confidence score
        """
        normalized_score = min(interaction_score / max_score, 1.0)
        return self.min_confidence + self.alpha * normalized_score
    
    def calculate_adaptive_confidence(
        self, 
        interaction_score: float, 
        user_avg_score: float,
        global_avg_score: float
    ) -> float:
        """
        Calculate adaptive confidence that considers user and global behavior
        
        Args:
            interaction_score: Raw interaction score
            user_avg_score: User's average interaction score
            global_avg_score: Global average interaction score
            
        Returns:
            Adaptive confidence score
        """
        # Normalize against user's typical behavior
        user_normalized = interaction_score / max(user_avg_score, 1.0)
        
        # Normalize against global behavior  
        global_normalized = interaction_score / max(global_avg_score, 1.0)
        
        # Combine both normalizations (weighted average)
        combined_normalized = 0.7 * user_normalized + 0.3 * global_normalized
        
        return self.min_confidence + self.alpha * min(combined_normalized, 1.0)


class InteractionQualityScorer:
    def __init__(self):
        self.temporal_weighting = TemporalWeighting()
        self.confidence_scoring = ConfidenceScoring()
    
    def calculate_interaction_weights(self, session: Session) -> Dict[str, Dict[str, float]]:
        """
        Calculate comprehensive interaction weights considering:
        - BM25 scoring
        - Temporal decay
        - Confidence scoring
        
        Returns:
            Dict mapping user_id -> book_id -> weight
        """
        # Get all interactions with timestamps
        interactions = session.execute(
            select(InteractionScore)
        ).scalars().all()
        
        # Calculate user and global statistics
        user_stats = self._calculate_user_stats(session)
        global_avg = self._calculate_global_avg_score(session)
        
        weights = {}
        now = datetime.now()
        
        for interaction in interactions:
            user_id = str(interaction.user_id)
            book_id = str(interaction.book_id)
            
            if user_id not in weights:
                weights[user_id] = {}
            
            # Calculate days elapsed
            days_elapsed = 0
            if interaction.updated_at:
                days_elapsed = (now - interaction.updated_at).days
            
            # Apply temporal weighting
            temporal_score = self.temporal_weighting.apply_decay(interaction.score, days_elapsed)
            temporal_score = self.temporal_weighting.apply_recency_boost(temporal_score, days_elapsed)
            
            # Calculate adaptive confidence
            user_avg = user_stats.get(user_id, global_avg)
            confidence = self.confidence_scoring.calculate_adaptive_confidence(
                temporal_score, user_avg, global_avg
            )
            
            # Final weight combines score and confidence
            final_weight = temporal_score * (confidence / 100.0)  # Normalize confidence
            weights[user_id][book_id] = final_weight
        
        return weights
    
    def _calculate_user_stats(self, session: Session) -> Dict[str, float]:
        """Calculate average interaction score per user"""
        result = session.execute(
            select(
                InteractionScore.user_id,
                func.avg(InteractionScore.score).label('avg_score')
            )
            .group_by(InteractionScore.user_id)
        ).all()
        
        return {str(row.user_id): float(row.avg_score or 0) for row in result}
    
    def _calculate_global_avg_score(self, session: Session) -> float:
        """Calculate global average interaction score"""
        result = session.execute(
            select(func.avg(InteractionScore.score))
        ).scalar()
        
        return float(result or 0)


def get_interaction_quality_scorer() -> InteractionQualityScorer:
    """Factory function to get interaction quality scorer"""
    return InteractionQualityScorer()