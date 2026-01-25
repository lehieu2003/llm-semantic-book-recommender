from ast import Dict
import asyncio
from typing import Any
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel, Field
from app.core.config import settings
from langchain_core.tools import Tool, tool
from app.services.advanced_search_service import get_advanced_search_service
from app.services.llm.utils.search import GoogleSearchAPIWrapper
import os
search_service = get_advanced_search_service()
search = GoogleSearchAPIWrapper(
    google_api_key=settings.GOOGLE_API_KEY,
    google_cse_id=settings.GOOGLE_CSE_ID,
)


def semantic_search_books(query: str, top_k: int=10, search_type: str="semantic"):
    print(f"DEBUG - Performing {search_type} search for query: {query} with top_k={top_k}")
    res= asyncio.run(search_service.semantic_search_v2(query=query, limit=top_k, threshold=0.8))
    if len(res) == 0:
        return {"status": "not_found", "results": [], "message": "No results found"}
    return {"status": "success", "results": res}

class BookFilters(BaseModel):
    """Structured filters for book search."""
    author: str | None = Field(None, description="Filter by author name")
    year_min: int | None = Field(None, description="Minimum publication year")
    year_max: int | None = Field(None, description="Maximum publication year")
    genre: str | None = Field(None, description="Filter by genre or category")
    min_pages: int | None = Field(None, description="Minimum page count")
    max_pages: int | None = Field(None, description="Maximum page count")
    language: str | None = Field(None, description="Filter by book language")

class HybridSearchInput(BaseModel):
    semantic_query: str = Field(description="The core semantic search terms")
    filters: BookFilters = Field(default_factory=BookFilters, description="Structured filters")
    sort_by: str = Field(default="relevance", description="How to sort: relevance, year, rating, or popularity")
    limit: int = Field(default=10, description="Number of results to return")

@tool(args_schema=HybridSearchInput)
def hybrid_search_books(semantic_query: str=None, filters: BookFilters=None, sort_by: str = "relevance", limit: int = 10):
    """Search for books using both semantic similarity and structured filters like author, year, genre, etc."""
    print(f"DEBUG - Performing hybrid search with query: {semantic_query}, filters: {filters}, sort_by: {sort_by}, limit: {limit}")
    filters_dict = filters.model_dump() if filters else {}
    res= asyncio.run(search_service.hybrid_search(semantic_query=semantic_query, filters=filters_dict, sort_by=sort_by, limit=limit))
    if len(res['books']) == 0:
        return {"status": "not_found", "results": [], "message": "No results found"}
    return {"status": "success", "results": res['books']}
    

def search_books(query: str):
    res=asyncio.run(search.results_with_scraping(query=query, num_results=4))
    return res
tools = [
    Tool(
        name="google_search",
        description="Dùng để tìm kiếm thông tin mới nhất trên Google. Trả về một danh sách kết quả.",
        func=search_books,
    ),
    Tool(
        name="semantic_search_books",
        description="""Search for books of ANY TYPE using semantic search. 
            This tool can find all types of books: fiction, non-fiction, cookbooks, 
            technical books, children's books, textbooks, etc.""",
        kwargs={
            "args_schema": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": """
                        The search query. If the user asks for books similar to a title, 
                            convert it to descriptive tags or genres instead of copying the sentence.
                        """,
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "The number of results to return.",
                    },
                    "search_type": {
                        "type": "string",
                        "description": "The search type: semantic or exact.",
                    },
                },
                "required": ["query", "top_k", "search_type"],
            }
        },
        func=semantic_search_books,
    ),
    hybrid_search_books,

]

# llm = ChatGoogleGenerativeAI(
#     model="gemini-2.0-flash",
#     google_api_key="AIzaSyBms2CQU-kPlnebjKquAwoaVxmPNjowlcw", 
# )

llm = ChatDeepSeek(
    model="deepseek-chat",
    api_key= os.getenv('DEEPSEEK_API_KEY'),      
)

llm_with_tools = llm.bind_tools(tools)
