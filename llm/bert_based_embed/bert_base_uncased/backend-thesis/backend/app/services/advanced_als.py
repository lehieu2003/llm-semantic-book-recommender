"""
Advanced ALS (Alternating Least Squares) Implementation for Collaborative Filtering
"""
import numpy as np
from scipy.sparse import csr_matrix
from typing import Dict, List, Tuple, Optional
import pickle
import os
from datetime import datetime
from sqlalchemy.orm import Session

try:
    from implicit.als import AlternatingLeastSquares
    from implicit.evaluation import precision_at_k, mean_average_precision_at_k
    IMPLICIT_AVAILABLE = True
except ImportError:
    IMPLICIT_AVAILABLE = False

from app.services.enhanced_matrix import EnhancedUserItemMatrix, get_enhanced_matrix_builder
from app.models.entity import InteractionScore, Book


class AdvancedALS:
    def __init__(
        self,
        factors: int = 32,
        regularization: float = 0.05,
        alpha: float = 40.0,
        iterations: int = 15,
        use_gpu: bool = False,
        random_state: int = 42
    ):
        """
        Initialize Advanced ALS model with optimized parameters
        
        Args:
            factors: Number of latent factors (embedding dimensions)
            regularization: L2 regularization strength
            alpha: Confidence scaling parameter for implicit feedback
            iterations: Number of training iterations
            use_gpu: Whether to use GPU acceleration (requires cupy)
            random_state: Random seed for reproducibility
        """
        if not IMPLICIT_AVAILABLE:
            raise ImportError("implicit library not installed. Run: pip install implicit")
        
        self.factors = factors
        self.regularization = regularization
        self.alpha = alpha
        self.iterations = iterations
        self.use_gpu = use_gpu
        self.random_state = random_state
        
        # Initialize model
        self.model = AlternatingLeastSquares(
            factors=factors,
            regularization=regularization,
            alpha=alpha,
            iterations=iterations,
            use_gpu=use_gpu,
            random_state=random_state,
            calculate_training_loss=True
        )
        
        # Matrix components
        self.user_item_matrix: Optional[csr_matrix] = None
        self.confidence_matrix: Optional[csr_matrix] = None
        self.item_user_matrix: Optional[csr_matrix] = None  # Transposed for item-based operations
        
        # Mappings
        self.user_to_idx: Dict[str, int] = {}
        self.idx_to_user: Dict[int, str] = {}
        self.item_to_idx: Dict[str, int] = {}
        self.idx_to_item: Dict[int, str] = {}
        
        # Model state
        self.is_trained = False
        self.training_loss_history: List[float] = []
    
    def load_matrix_from_enhanced_builder(self, matrix_builder: EnhancedUserItemMatrix):
        """Load matrix and mappings from enhanced matrix builder"""
        if matrix_builder.matrix is None or matrix_builder.confidence_matrix is None:
            raise ValueError("Enhanced matrix not built. Call build_matrix() first.")
        
        self.user_item_matrix = matrix_builder.matrix
        self.confidence_matrix = matrix_builder.confidence_matrix
        self.item_user_matrix = self.user_item_matrix.T  # Transpose for item-based operations
        
        # Copy mappings
        self.user_to_idx = matrix_builder.user_to_idx.copy()
        self.idx_to_user = matrix_builder.idx_to_user.copy()
        self.item_to_idx = matrix_builder.item_to_idx.copy()
        self.idx_to_item = matrix_builder.idx_to_item.copy()
    
    def apply_confidence_weighting(self):
        """Apply confidence weighting to the user-item matrix"""
        if self.user_item_matrix is None or self.confidence_matrix is None:
            raise ValueError("Matrices not loaded")
        
        # Apply confidence weighting: final_matrix = preference * confidence
        self.user_item_matrix = self.user_item_matrix.multiply(self.confidence_matrix)
    
    def train(self, show_progress: bool = True):
        """
        Train the ALS model with confidence weighting
        
        Args:
            show_progress: Whether to show training progress
        """
        if self.user_item_matrix is None:
            raise ValueError("Matrix not loaded. Call load_matrix_from_enhanced_builder() first.")
        
        print(f"Training ALS model with {self.factors} factors, {self.iterations} iterations")
        
        # Apply confidence weighting before training
        self.apply_confidence_weighting()
        
        # Train the model
        self.model.fit(
            self.user_item_matrix,
            show_progress=show_progress
        )
        
        self.is_trained = True
        print("ALS model training completed")
    
    def recommend_for_user(
        self, 
        user_id: str, 
        n_items: int = 10,
        filter_already_liked: bool = True,
        recalculate_user: bool = False
    ) -> List[Tuple[str, float]]:
        """
        Generate recommendations for a specific user
        
        Args:
            user_id: User ID to generate recommendations for
            n_items: Number of items to recommend
            filter_already_liked: Filter out items user already interacted with
            recalculate_user: Recalculate user factors (for new users)
            
        Returns:
            List of (item_id, score) tuples sorted by score descending
        """
        if not self.is_trained:
            raise ValueError("Model not trained. Call train() first.")
        
        if user_id not in self.user_to_idx:
            print(f"Warning: User {user_id} not found in training data")
            return []
        
        user_idx = self.user_to_idx[user_id]
        
        # Get recommendations from model
        recommended_items, scores = self.model.recommend(
            user_idx,
            self.user_item_matrix[user_idx],
            N=n_items,
            filter_already_liked_items=filter_already_liked,
            recalculate_user=recalculate_user
        )
        
        # Convert indices back to item IDs
        recommendations = [
            (self.idx_to_item[item_idx], float(score))
            for item_idx, score in zip(recommended_items, scores)
        ]
        
        return recommendations
    
    def get_similar_items(self, item_id: str, n_items: int = 10) -> List[Tuple[str, float]]:
        """
        Get items similar to a given item
        
        Args:
            item_id: Item ID to find similar items for
            n_items: Number of similar items to return
            
        Returns:
            List of (similar_item_id, similarity_score) tuples
        """
        if not self.is_trained:
            raise ValueError("Model not trained. Call train() first.")
        
        if item_id not in self.item_to_idx:
            print(f"Warning: Item {item_id} not found in training data")
            return []
        
        item_idx = self.item_to_idx[item_id]
        
        # Get similar items from model
        similar_items, scores = self.model.similar_items(item_idx, N=n_items)
        
        # Convert indices back to item IDs
        similarities = [
            (self.idx_to_item[similar_idx], float(score))
            for similar_idx, score in zip(similar_items, scores)
        ]
        
        return similarities
    
    def get_similar_users(self, user_id: str, n_users: int = 10) -> List[Tuple[str, float]]:
        """
        Get users similar to a given user
        
        Args:
            user_id: User ID to find similar users for
            n_users: Number of similar users to return
            
        Returns:
            List of (similar_user_id, similarity_score) tuples
        """
        if not self.is_trained:
            raise ValueError("Model not trained. Call train() first.")
        
        if user_id not in self.user_to_idx:
            print(f"Warning: User {user_id} not found in training data")
            return []
        
        user_idx = self.user_to_idx[user_id]
        
        # Get similar users from model
        similar_users, scores = self.model.similar_users(user_idx, N=n_users)
        
        # Convert indices back to user IDs
        similarities = [
            (self.idx_to_user[similar_idx], float(score))
            for similar_idx, score in zip(similar_users, scores)
        ]
        
        return similarities
    
    def explain_recommendation(self, user_id: str, item_id: str, n_features: int = 5) -> Dict:
        """
        Explain why an item was recommended to a user
        
        Args:
            user_id: User ID
            item_id: Item ID
            n_features: Number of top features to show
            
        Returns:
            Dictionary with explanation details
        """
        if not self.is_trained:
            raise ValueError("Model not trained. Call train() first.")
        
        if user_id not in self.user_to_idx or item_id not in self.item_to_idx:
            return {"error": "User or item not found"}
        
        user_idx = self.user_to_idx[user_id]
        item_idx = self.item_to_idx[item_id]
        
        # Get user and item factors
        user_factors = self.model.user_factors[user_idx]
        item_factors = self.model.item_factors[item_idx]
        
        # Calculate feature contributions
        contributions = user_factors * item_factors
        top_features = np.argsort(np.abs(contributions))[-n_features:][::-1]
        
        return {
            "user_id": user_id,
            "item_id": item_id,
            "predicted_score": float(np.dot(user_factors, item_factors)),
            "top_feature_contributions": [
                {"feature_idx": int(idx), "contribution": float(contributions[idx])}
                for idx in top_features
            ]
        }
    
    def get_model_stats(self) -> Dict:
        """Get comprehensive model statistics"""
        if not self.is_trained:
            return {"error": "Model not trained yet"}
        
        # Basic model info
        stats = {
            "factors": self.factors,
            "regularization": self.regularization,
            "alpha": self.alpha,
            "iterations": self.iterations,
            "is_trained": self.is_trained,
            "model_type": type(self.model).__name__ if self.model else "None"
        }
        
        # User/item counts
        stats.update({
            "n_users": len(self.user_to_idx) if self.user_to_idx else 0,
            "n_items": len(self.item_to_idx) if self.item_to_idx else 0,
            "user_mappings_loaded": bool(self.user_to_idx),
            "item_mappings_loaded": bool(self.item_to_idx)
        })
        
        # Matrix info
        if self.user_item_matrix is not None:
            n_interactions = self.user_item_matrix.nnz
            total_cells = self.user_item_matrix.shape[0] * self.user_item_matrix.shape[1]
            sparsity = 1 - (n_interactions / total_cells) if total_cells > 0 else 1.0
            
            stats.update({
                "matrix_loaded": True,
                "matrix_shape": list(self.user_item_matrix.shape),
                "matrix_sparsity": float(sparsity),
                "n_interactions": int(n_interactions)
            })
        else:
            stats.update({
                "matrix_loaded": False,
                "matrix_shape": None,
                "matrix_sparsity": None,
                "n_interactions": 0
            })
        
        # Model factor shapes
        if hasattr(self.model, 'user_factors') and self.model.user_factors is not None:
            stats["user_factors_shape"] = list(self.model.user_factors.shape)
        if hasattr(self.model, 'item_factors') and self.model.item_factors is not None:
            stats["item_factors_shape"] = list(self.model.item_factors.shape)
        
        return stats
    
    def save_model(self, filepath: str):
        """Save trained model and mappings"""
        if not self.is_trained:
            raise ValueError("Model not trained. Cannot save untrained model.")
        
        model_data = {
            "model": self.model,
            "user_item_matrix": self.user_item_matrix,
            "confidence_matrix": self.confidence_matrix,
            "item_user_matrix": self.item_user_matrix,
            "user_to_idx": self.user_to_idx,
            "idx_to_user": self.idx_to_user,
            "item_to_idx": self.item_to_idx,
            "idx_to_item": self.idx_to_item,
            "factors": self.factors,
            "regularization": self.regularization,
            "alpha": self.alpha,
            "iterations": self.iterations,
            "is_trained": self.is_trained,
            "training_timestamp": datetime.now()
        }
        
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)
        
        print(f"Model saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load trained model and all components from file"""
        try:
            with open(filepath, 'rb') as f:
                model_data = pickle.load(f)
            
            self.model = model_data["model"]
            
            # Load matrices if available (for backward compatibility)
            self.user_item_matrix = model_data.get("user_item_matrix", None)
            self.confidence_matrix = model_data.get("confidence_matrix", None)
            self.item_user_matrix = model_data.get("item_user_matrix", None)
            
            self.user_to_idx = model_data.get("user_to_idx", {})
            self.idx_to_user = model_data.get("idx_to_user", {})
            self.item_to_idx = model_data.get("item_to_idx", {})
            self.idx_to_item = model_data.get("idx_to_item", {})
            self.factors = model_data.get("factors", 100)
            self.regularization = model_data.get("regularization", 0.01)
            self.alpha = model_data.get("alpha", 40.0)
            self.iterations = model_data.get("iterations", 50)
            self.is_trained = model_data.get("is_trained", False)
            
            # Validate critical components
            if not self.user_to_idx or not self.item_to_idx:
                print("Warning: User or item mappings are empty")
            
            print(f"Model loaded from {filepath}")
            print(f"Matrix loaded: {self.user_item_matrix is not None}")
            print(f"Mappings loaded - Users: {len(self.user_to_idx)}, Items: {len(self.item_to_idx)}")
            
        except Exception as e:
            print(f"Error loading model: {e}")
            raise


def get_advanced_als(
    factors: int = 32,
    regularization: float = 0.05,
    alpha: float = 40.0,
    iterations: int = 15
) -> AdvancedALS:
    """Factory function to get Advanced ALS instance"""
    return AdvancedALS(factors, regularization, alpha, iterations)