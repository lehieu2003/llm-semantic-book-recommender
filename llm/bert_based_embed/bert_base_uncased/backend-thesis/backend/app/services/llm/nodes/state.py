from typing import Any, List, Optional
from typing import TypedDict
from langchain_core.messages.ai import AIMessage

class RAGState(TypedDict):
    input: str
    retrieved_docs: list[dict] = []
    similar_search_params: Optional[dict] = None
    tool_call: Optional[dict] = None
    output: Optional[str] = None
    tool_response: Optional[str] = None
    is_dangerous_input: Optional[bool] = False
    error_message: Optional[str] = None
    session_id: str
    user_id: str
    query_type: Optional[dict] = None
    response: Optional[AIMessage] = None
    messages: List[AIMessage] = []
    history: Any = []
    cache_hit: Optional[bool] = False
    books: Optional[list] = []
    tool_call_count: int = 0  # Track số lần gọi tool để tránh vòng lặp