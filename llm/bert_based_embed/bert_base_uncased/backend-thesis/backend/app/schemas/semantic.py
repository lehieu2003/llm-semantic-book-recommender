from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class SemanticSearchRequest(BaseModel):
    """Schema for semantic search request"""
    query: str = Field(..., description="Search query text")
    top_k: int = Field(5, description="Number of results to return")
    search_type: str = Field("semantic", description="Search type: semantic or exact")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "fantasy books with strong female protagonists",
                "top_k": 5,
                "search_type": "semantic"
            }
        }

class SemanticSearchResponse(BaseModel):
    """Schema for semantic search response"""
    results: List[Dict[str, Any]]
    
    class Config:
        json_schema_extra = {
            "example": {
                "results": [
                    {
                        "isbn13": "9780156012195",
                        "title": "The Left Hand of Darkness",
                        "authors": "Ursula K. Le Guin",
                        "similarity": 0.89,
                        "description": "A groundbreaking work of science fiction...",
                        "image_url": "https://example.com/book.jpg"
                    }
                ]
            }
        }

# Adding the classes that are imported in __init__.py
class SemanticRequest(BaseModel):
    """Alias for SemanticSearchRequest for consistency with other endpoints"""
    query: str = Field(..., description="Search query text")
    top_k: int = Field(5, description="Number of results to return")
    search_type: str = Field("semantic", description="Search type: semantic or exact")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "fantasy books with strong female protagonists",
                "top_k": 5,
                "search_type": "semantic"
            }
        }

class SemanticResponse(BaseModel):
    """Alias for SemanticSearchResponse for consistency with other endpoints"""
    results: List[Dict[str, Any]]
    
    class Config:
        json_schema_extra = {
            "example": {
                "results": [
                    {
                        "isbn13": "9780156012195",
                        "title": "The Left Hand of Darkness",
                        "authors": "Ursula K. Le Guin",
                        "similarity": 0.89,
                        "description": "A groundbreaking work of science fiction...",
                        "image_url": "https://example.com/book.jpg"
                    }
                ]
            }
        }
