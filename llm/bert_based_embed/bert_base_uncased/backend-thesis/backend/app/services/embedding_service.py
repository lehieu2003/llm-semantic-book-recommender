from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Optional, Dict, Any
import asyncio
import functools
import logging
from pathlib import Path
import json

from app.core.config import settings

logger = logging.getLogger(__name__)

class EmbeddingService:
    """
    Service for generating text embeddings using BERT-based models.
    Provides async support and caching capabilities.
    """
    
    def __init__(self):
        self.model: Optional[SentenceTransformer] = None
        self.model_name: str = settings.BERT_MODEL_NAME
        self.embedding_dimension: int = settings.EMBEDDING_DIMENSION
        self.cache: Dict[str, List[float]] = {}
        self.max_cache_size: int = 1000
        
    async def init_model(self, model_name: Optional[str] = None) -> bool:
        """
        Initialize BERT model asynchronously.
        
        Args:
            model_name: Optional model name to override default
            
        Returns:
            bool: True if initialization successful, False otherwise
        """
        if self.model is not None:
            logger.info("BERT model already initialized")
            return True
            
        try:
            model_to_load = model_name or self.model_name
            logger.info(f"🤖 Loading BERT model: {model_to_load}")
            
            # Run in thread pool to avoid blocking the event loop
            loop = asyncio.get_event_loop()
            self.model = await loop.run_in_executor(
                None, 
                functools.partial(SentenceTransformer, model_to_load)
            )
            
            self.model_name = model_to_load
            logger.info(f"✅ BERT model loaded successfully: {model_to_load}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error loading BERT model: {e}")
            return False
    
    async def get_embedding(self, text: str, use_cache: bool = True) -> Optional[List[float]]:
        """
        Generate embedding for a single text.
        
        Args:
            text: Input text to embed
            use_cache: Whether to use/store in cache
            
        Returns:
            List of floats representing the embedding, or None if error
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for embedding")
            return None
            
        # Check cache first
        if use_cache and text in self.cache:
            return self.cache[text]
            
        # Ensure model is loaded
        if self.model is None:
            success = await self.init_model()
            if not success:
                return None
        
        try:
            # Run encoding in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            embedding = await loop.run_in_executor(
                None,
                functools.partial(
                    self.model.encode,
                    [text],
                    convert_to_tensor=False,
                    show_progress_bar=False,
                    normalize_embeddings=True  # L2 normalization for better similarity computation
                )
            )
            
            result = embedding[0].tolist()
            
            # Cache result if enabled
            if use_cache:
                self._add_to_cache(text, result)
                
            return result
            
        except Exception as e:
            logger.error(f"❌ Error generating embedding for text: {e}")
            return None
    
    async def get_embeddings_batch(
        self, 
        texts: List[str], 
        batch_size: int = 32,
        use_cache: bool = True
    ) -> List[Optional[List[float]]]:
        """
        Generate embeddings for multiple texts efficiently.
        
        Args:
            texts: List of input texts
            batch_size: Batch size for processing
            use_cache: Whether to use/store in cache
            
        Returns:
            List of embeddings (same order as input)
        """
        if not texts:
            return []
            
        # Ensure model is loaded
        if self.model is None:
            success = await self.init_model()
            if not success:
                return [None] * len(texts)
        
        results = []
        
        try:
            # Process in batches
            for i in range(0, len(texts), batch_size):
                batch_texts = texts[i:i + batch_size]
                
                # Check cache for existing embeddings
                batch_results = []
                texts_to_process = []
                cache_positions = []
                
                for j, text in enumerate(batch_texts):
                    if use_cache and text in self.cache:
                        batch_results.append(self.cache[text])
                    else:
                        batch_results.append(None)
                        texts_to_process.append(text)
                        cache_positions.append(j)
                
                # Process texts not in cache
                if texts_to_process:
                    loop = asyncio.get_event_loop()
                    embeddings = await loop.run_in_executor(
                        None,
                        functools.partial(
                            self.model.encode,
                            texts_to_process,
                            convert_to_tensor=False,
                            show_progress_bar=False,
                            normalize_embeddings=True
                        )
                    )
                    
                    # Update results and cache
                    for k, embedding in enumerate(embeddings):
                        position = cache_positions[k]
                        embedding_list = embedding.tolist()
                        batch_results[position] = embedding_list
                        
                        # Cache result
                        if use_cache:
                            text = texts_to_process[k]
                            self._add_to_cache(text, embedding_list)
                
                results.extend(batch_results)
                
            return results
            
        except Exception as e:
            logger.error(f"❌ Error generating batch embeddings: {e}")
            return [None] * len(texts)
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.
        
        Args:
            vec1: First vector
            vec2: Second vector
            
        Returns:
            Cosine similarity score (-1 to 1)
        """
        try:
            vec1_np = np.array(vec1)
            vec2_np = np.array(vec2)
            
            # Calculate dot product
            dot_product = np.dot(vec1_np, vec2_np)
            
            # Calculate norms
            norm1 = np.linalg.norm(vec1_np)
            norm2 = np.linalg.norm(vec2_np)
            
            # Avoid division by zero
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            return float(dot_product / (norm1 * norm2))
            
        except Exception as e:
            logger.error(f"❌ Error calculating cosine similarity: {e}")
            return 0.0
    
    def _add_to_cache(self, text: str, embedding: List[float]) -> None:
        """Add embedding to cache with size limit."""
        if len(self.cache) >= self.max_cache_size:
            # Remove oldest entry (simple FIFO)
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
        
        self.cache[text] = embedding
    
    def clear_cache(self) -> None:
        """Clear the embedding cache."""
        self.cache.clear()
        logger.info("Embedding cache cleared")
    
    def get_cache_info(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "cache_size": len(self.cache),
            "max_cache_size": self.max_cache_size,
            "model_name": self.model_name,
            "model_loaded": self.model is not None
        }

# Global instance
embedding_service = EmbeddingService()

def get_embedding_service() -> EmbeddingService:
    """Dependency injection for EmbeddingService."""
    return embedding_service

# Legacy compatibility function (similar to UI_v6)
async def get_embedding(text: str) -> Optional[List[float]]:
    """
    Legacy function for compatibility with UI_v6 style.
    
    Args:
        text: Text to embed
        
    Returns:
        Embedding vector or None
    """
    return await embedding_service.get_embedding(text)

# Initialize model on startup
async def init_bert_model() -> bool:
    """Initialize BERT model on application startup."""
    return await embedding_service.init_model()