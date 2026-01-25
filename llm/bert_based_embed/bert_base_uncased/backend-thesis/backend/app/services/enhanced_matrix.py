"""
Enhanced User-Item Matrix with BM25 scoring and temporal weighting
"""
import numpy as np
from scipy.sparse import csr_matrix, lil_matrix
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select, text
from uuid import UUID
import pickle
import os

from app.models.entity import InteractionScore, Book, User
from app.services.bm25_scoring import BM25Scorer, get_bm25_scorer


class EnhancedUserItemMatrix:
    def __init__(self, bm25_scorer: Optional[BM25Scorer] = None):
        self.bm25_scorer = bm25_scorer or get_bm25_scorer()
        self.user_to_idx: Dict[str, int] = {}
        self.idx_to_user: Dict[int, str] = {}
        self.item_to_idx: Dict[str, int] = {}
        self.idx_to_item: Dict[int, str] = {}
        self.matrix: Optional[csr_matrix] = None
        self.confidence_matrix: Optional[csr_matrix] = None
        
    def _build_mappings(self, session: Session) -> Tuple[List[str], List[str]]:
        """Build user and item ID mappings"""
        # Get all users who have interactions
        users = session.execute(
            select(InteractionScore.user_id)
            .distinct()
        ).scalars().all()
        
        # Get all books that have interactions
        books = session.execute(
            select(InteractionScore.book_id)
            .distinct()
        ).scalars().all()
        
        user_ids = [str(uid) for uid in users]
        book_ids = [str(bid) for bid in books]
        
        # Build mappings
        self.user_to_idx = {uid: idx for idx, uid in enumerate(user_ids)}
        self.idx_to_user = {idx: uid for idx, uid in enumerate(user_ids)}
        self.item_to_idx = {bid: idx for idx, bid in enumerate(book_ids)}
        self.idx_to_item = {idx: bid for idx, bid in enumerate(book_ids)}
        
        return user_ids, book_ids
    
    def _calculate_confidence_score(self, bm25_score: float, alpha: float = 40.0) -> float:
        """
        Calculate confidence score for implicit feedback
        confidence = 1 + alpha * normalized_score
        """
        return 1.0 + alpha * min(bm25_score, 1.0)  # Cap at 1.0 to prevent extreme values
    
    def build_matrix(self, session: Session, use_bm25: bool = True) -> Tuple[csr_matrix, csr_matrix]:
        """
        Build user-item matrix with BM25 scoring and confidence weights
        
        Returns:
            Tuple of (preference_matrix, confidence_matrix)
        """
        user_ids, book_ids = self._build_mappings(session)
        n_users, n_items = len(user_ids), len(book_ids)
        
        # Initialize sparse matrices
        preference_matrix = lil_matrix((n_users, n_items), dtype=np.float32)
        confidence_matrix = lil_matrix((n_users, n_items), dtype=np.float32)
        
        if use_bm25:
            # Calculate BM25 scores for all interactions
            bm25_scores = self.bm25_scorer.batch_calculate_bm25_scores(session)
            
            for user_id, book_id, bm25_score, _ in bm25_scores:
                if user_id in self.user_to_idx and book_id in self.item_to_idx:
                    user_idx = self.user_to_idx[user_id]
                    item_idx = self.item_to_idx[book_id]
                    
                    # Normalize BM25 score to [0, 1] for preference matrix
                    normalized_score = min(bm25_score / 10.0, 1.0)  # Adjust divisor as needed
                    preference_matrix[user_idx, item_idx] = normalized_score
                    
                    # Calculate confidence based on BM25 score
                    confidence_score = self._calculate_confidence_score(normalized_score)
                    confidence_matrix[user_idx, item_idx] = confidence_score
        else:
            # Use original interaction scores
            interactions = session.execute(
                select(InteractionScore)
            ).scalars().all()
            
            for interaction in interactions:
                user_id = str(interaction.user_id)
                book_id = str(interaction.book_id)
                
                if user_id in self.user_to_idx and book_id in self.item_to_idx:
                    user_idx = self.user_to_idx[user_id]
                    item_idx = self.item_to_idx[book_id]
                    
                    # Normalize original score
                    normalized_score = min(interaction.score / 100.0, 1.0)  # Adjust based on your score range
                    preference_matrix[user_idx, item_idx] = normalized_score
                    confidence_matrix[user_idx, item_idx] = self._calculate_confidence_score(normalized_score)
        
        # Convert to CSR format for efficient operations
        self.matrix = preference_matrix.tocsr()
        self.confidence_matrix = confidence_matrix.tocsr()
        
        return self.matrix, self.confidence_matrix
    
    def add_user_interaction(self, user_id: str, book_id: str, score: float, session: Session):
        """
        Add or update a single user-item interaction
        """
        if self.matrix is None or self.confidence_matrix is None:
            raise ValueError("Matrix not built yet. Call build_matrix() first.")
        
        # Check if user/item exists in mappings
        if user_id not in self.user_to_idx:
            # Handle new user - would need to rebuild matrix or use incremental approach
            print(f"Warning: New user {user_id} not in current matrix")
            return
            
        if book_id not in self.item_to_idx:
            print(f"Warning: New book {book_id} not in current matrix")
            return
        
        user_idx = self.user_to_idx[user_id]
        item_idx = self.item_to_idx[book_id]
        
        # Calculate BM25 score for this single interaction
        # This is a simplified version - in practice, you'd want to recalculate stats
        user_counts, avg_interactions = self.bm25_scorer.calculate_user_interaction_stats(session)
        book_counts, total_users = self.bm25_scorer.calculate_book_popularity_stats(session)
        
        user_interaction_count = user_counts.get(user_id, 1)
        book_user_count = book_counts.get(book_id, 1)
        
        bm25_score = self.bm25_scorer.calculate_bm25_weight(
            score, user_interaction_count, avg_interactions, book_user_count, total_users
        )
        
        normalized_score = min(bm25_score / 10.0, 1.0)
        confidence_score = self._calculate_confidence_score(normalized_score)
        
        # Update matrices (convert to lil for efficient single element updates)
        preference_lil = self.matrix.tolil()
        confidence_lil = self.confidence_matrix.tolil()
        
        preference_lil[user_idx, item_idx] = normalized_score
        confidence_lil[user_idx, item_idx] = confidence_score
        
        # Convert back to CSR
        self.matrix = preference_lil.tocsr()
        self.confidence_matrix = confidence_lil.tocsr()
    
    def get_user_interactions(self, user_id: str) -> np.ndarray:
        """Get all interactions for a specific user"""
        if user_id not in self.user_to_idx:
            return np.array([])
        
        user_idx = self.user_to_idx[user_id]
        return self.matrix[user_idx].toarray().flatten()
    
    def get_matrix_stats(self) -> Dict:
        """Get statistics about the user-item matrix"""
        if self.matrix is None:
            return {
                "error": "No matrix built yet",
                "n_users": 0,
                "n_items": 0,
                "n_interactions": 0,
                "sparsity": 0.0,
                "density": 0.0
            }
        
        n_users, n_items = self.matrix.shape
        n_interactions = self.matrix.nnz
        sparsity = 1 - (n_interactions / (n_users * n_items))
        
        # Calculate additional statistics
        user_interactions = np.array(self.matrix.sum(axis=1)).flatten()
        book_interactions = np.array(self.matrix.sum(axis=0)).flatten()
        
        return {
            "n_users": int(n_users),
            "n_items": int(n_items),
            "n_interactions": int(n_interactions),
            "sparsity": float(sparsity),
            "density": float(1 - sparsity),
            "avg_user_interactions": float(np.mean(user_interactions)) if len(user_interactions) > 0 else 0.0,
            "avg_book_interactions": float(np.mean(book_interactions)) if len(book_interactions) > 0 else 0.0,
            "max_user_interactions": int(np.max(user_interactions)) if len(user_interactions) > 0 else 0,
            "max_book_interactions": int(np.max(book_interactions)) if len(book_interactions) > 0 else 0,
            "matrix_format": str(type(self.matrix).__name__)
        }
    
    def save_matrix(self, filepath: str):
        """Save matrix and mappings to file"""
        if self.matrix is None:
            raise ValueError("No matrix to save. Build matrix first.")
            
        data = {
            "matrix": self.matrix,
            "confidence_matrix": self.confidence_matrix,
            "user_to_idx": self.user_to_idx,
            "idx_to_user": self.idx_to_user,
            "item_to_idx": self.item_to_idx,
            "idx_to_item": self.idx_to_item
        }
        
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'wb') as f:
            pickle.dump(data, f)
    
    def load_matrix(self, filepath: str):
        """Load matrix and mappings from file"""
        with open(filepath, 'rb') as f:
            data = pickle.load(f)
        
        self.matrix = data["matrix"]
        self.confidence_matrix = data["confidence_matrix"]
        self.user_to_idx = data["user_to_idx"]
        self.idx_to_user = data["idx_to_user"]
        self.item_to_idx = data["item_to_idx"]
        self.idx_to_item = data["idx_to_item"]


def get_enhanced_matrix_builder() -> EnhancedUserItemMatrix:
    """Factory function to get enhanced matrix builder"""
    return EnhancedUserItemMatrix()