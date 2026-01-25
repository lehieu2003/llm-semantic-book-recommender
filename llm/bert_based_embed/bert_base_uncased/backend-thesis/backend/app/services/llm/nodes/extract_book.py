import json
from app.services.llm.nodes.state import RAGState


def extract_book(state: RAGState):
    """Extract books from tool response with consistent format {status, results, message}"""
    messages = state['messages']
    last_message = messages[-1]
    need_book_tool_name = ["semantic_search_books", "hybrid_search_books"]

    if last_message.name not in need_book_tool_name:
        return {}

    print(f"DEBUG - Extract book called for tool: {last_message.name}")

    content = last_message.content

    # Parse JSON if string
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError as e:
            print(f"ERROR - Failed to parse tool response as JSON: {e}")
            return {"books": []}

    # Handle consistent format: {status, results, message}
    if isinstance(content, dict):
        status = content.get("status", "unknown")
        results = content.get("results", [])
        
        print(f"DEBUG - Tool response status: {status}, results count: {len(results)}")
        
        if status == "not_found" or len(results) == 0:
            print("DEBUG - No books found from tool")
            return {"books": []}
        
        # Extract results
        return {"books": results}

    # Fallback: treat as list
    if isinstance(content, list):
        print(f"DEBUG - Content is list with {len(content)} items")
        return {"books": content}

    print(f"ERROR - Unsupported content type: {type(content)}")
    return {"books": []}