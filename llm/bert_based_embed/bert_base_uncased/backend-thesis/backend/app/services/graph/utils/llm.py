from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.utilities import GoogleSearchAPIWrapper
from app.core.config import settings
from langchain_core.tools import Tool
search = GoogleSearchAPIWrapper()
tools = [
    {
        "name": "semantic_search_books",
        "description": (
            "Search for books of ANY TYPE using semantic search. "
            "This tool can find all types of books: fiction, non-fiction, cookbooks, "
            "technical books, children's books, textbooks, etc."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "The search query. If the user asks for books similar to a title, "
                        "convert it to descriptive tags or genres instead of copying the sentence."
                    ),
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
        },
    },
    {
        "name": "hybrid_search_books",
        "description": (
            "Search for books using both semantic similarity and structured filters "
            "like author, year, genre, etc."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "semantic_query": {
                    "type": "string",
                    "description": "The core semantic search terms.",
                },
                "filters": {
                    "type": "object",
                    "properties": {
                        "author": {
                            "type": "string",
                            "description": "Filter by author name.",
                        },
                        "year_min": {
                            "type": "integer",
                            "description": "Minimum publication year.",
                        },
                        "year_max": {
                            "type": "integer",
                            "description": "Maximum publication year.",
                        },
                        "genre": {
                            "type": "string",
                            "description": "Filter by genre or category.",
                        },
                        "min_pages": {
                            "type": "integer",
                            "description": "Minimum page count.",
                        },
                        "max_pages": {
                            "type": "integer",
                            "description": "Maximum page count.",
                        },
                        "language": {
                            "type": "string",
                            "description": "Filter by book language.",
                        },
                    },
                },
                "sort_by": {
                    "type": "string",
                    "description": (
                        "How to sort results: relevance, year, rating, or popularity."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of results to return.",
                },
            },
            "required": ["semantic_query"],
        },
    },
    Tool(
        name="google_search",
        description="Dùng để tìm kiếm thông tin mới nhất trên Google. Trả về một danh sách kết quả.",
        func=search.run,
    ),
]

llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key="AIzaSyBms2CQU-kPlnebjKquAwoaVxmPNjowlcw",
).bind_tools(tools)
