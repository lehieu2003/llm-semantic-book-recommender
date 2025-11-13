import os
import sys
from typing import Dict, Any, List, Optional

from app.core.config import settings

# Import BERT embeddings utilities
# Add parent directory to path to import from root project
parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../../.."))
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

# Placeholder for embedding model
embedding_model = None
os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
def get_embedding_model():
    """
    Get or initialize embedding model.
    """
    global embedding_model
    
    if embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            embedding_model = SentenceTransformer(settings.BERT_MODEL_NAME,device="cpu")
            print(f"✅ BERT model loaded successfully: {settings.BERT_MODEL_NAME}")
        except Exception as e:
            print(f"❌ Error loading BERT model: {e}")
            return None
    
    return embedding_model

def get_embedding(text: str):
    """
    Generate embedding for a text using the loaded model.
    """
    model = get_embedding_model()
    if not model:
        return None
    
    try:
        embedding = model.encode([text], convert_to_tensor=False, show_progress_bar=False)
        return embedding[0].tolist()
    except Exception as e:
        print(f"❌ Error generating embedding: {e}")
        return None

async def search_books_by_query(query: str, top_k: int = 5, search_type: str = "semantic") -> List[Dict[str, Any]]:
    """
    Search books using different strategies.
    
    Args:
        query: The search query
        top_k: Number of results to return
        search_type: "semantic" for semantic search, "exact" for exact match
        
    Returns:
        List of book results
    """
    # You can integrate with your existing search function from Flask app
    try:
        import psycopg
        
        embedding = get_embedding(query)
        if not embedding:
            return []
        
        # Connect to DB
        conn = psycopg.connect(
            host=settings.DB_HOST,
            dbname=settings.DB_NAME,
            user=settings.DB_USER,
            password=settings.DB_PASS,
            port=settings.DB_PORT
        )
        
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                if search_type == "exact":
                    # Exact search query
                    query_str = """
                    SELECT 
                        b.isbn13,
                        b.title,
                        b.authors,
                        be.page_content,
                        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
                        b.description,
                        b.thumbnail,
                        b.average_rating,
                        b.ratings_count,
                        b.categories,
                        b.simple_categories
                    FROM book_embeddings_bert_base be
                    JOIN books b ON b.isbn13 = be.isbn13
                    ORDER BY be.embedding <=> %(embedding)s::vector
                    LIMIT %(top_k)s;
                    """
                else:
                    # Semantic search query
                    query_str = """
                    SELECT 
                        b.isbn13,
                        b.title,
                        b.authors,
                        be.page_content,
                        1 - (be.embedding <=> %(embedding)s::vector) AS similarity,
                        b.description,
                        b.thumbnail,
                        b.average_rating,
                        b.ratings_count,
                        b.categories,
                        b.simple_categories
                    FROM book_embeddings_bert_base be
                    JOIN books b ON b.isbn13 = be.isbn13
                    ORDER BY be.embedding <=> %(embedding)s::vector
                    LIMIT %(top_k)s;
                    """
                
                vector_str = "[" + ",".join(f"{x:.8f}" for x in embedding) + "]"
                cur.execute(query_str, {"embedding": vector_str, "top_k": top_k})
                results = cur.fetchall()
                
                books = []
                for book in results:
                    books.append({
                        "isbn13": book[0],
                        "title": book[1],
                        "authors": book[2],
                        "page_content": book[3],
                        "similarity": float(book[4]),
                        "description": book[5],
                        "image_url": book[6],
                        "average_rating": float(book[7]) if book[7] else None,
                        "ratings_count": book[8],
                        "categories": book[9],
                        "simple_categories": book[10]
                    })
                
                return books
                
        finally:
            conn.close()
            
    except Exception as e:
        print(f"❌ Error in search: {e}")
        return []

class SemanticSearch:
    """
    Class for semantic search operations.
    """
    
    @staticmethod
    async def search(query: str, top_k: int = 5, search_type: str = "semantic") -> List[Dict[str, Any]]:
        """
        Search books using semantic search.
        """
        return await search_books_by_query(query, top_k, search_type)

# Adding the missing class and function
class SemanticService:
    """
    Service for semantic search operations.
    """
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SemanticService, cls).__new__(cls)
            cls._instance.search_engine = SemanticSearch()
        return cls._instance
    
    async def search_books(self, query: str, top_k: int = 5, search_type: str = "semantic") -> List[Dict[str, Any]]:
        """
        Search books using semantic search.
        """
        return await self.search_engine.search(query, top_k, search_type)

# Singleton accessor
_semantic_service_instance = None

def get_semantic_service() -> SemanticService:
    """
    Get the singleton instance of SemanticService.
    """
    global _semantic_service_instance
    if _semantic_service_instance is None:
        _semantic_service_instance = SemanticService()
    return _semantic_service_instance
