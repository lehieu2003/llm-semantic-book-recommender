from typing import Optional
from typing import TypedDict


class RAGState(TypedDict):
    input: str
    retrieved_docs: list[dict] = []
    similar_search_params: Optional[dict] = None
    tool_call: Optional[dict] = None
    output: Optional[str] = None
    tool_response: Optional[str] = None
    is_dangerous_input: Optional[bool] = False
