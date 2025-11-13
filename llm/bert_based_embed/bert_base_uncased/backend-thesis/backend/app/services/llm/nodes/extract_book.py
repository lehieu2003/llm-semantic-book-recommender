import json
from app.services.llm.nodes.state import RAGState


def extract_book(state: RAGState):
    messages = state['messages']
    last_message = messages[-1]
    need_book_tool_name = ["semantic_search_books", "hybrid_search_books"]

    if last_message.name not in need_book_tool_name:
        return {}

    print(f"🔍 DEBUG - Extract book called")

    content = last_message.content

    # CASE 1: content là string → có thể là JSON string
    if isinstance(content, str):
        print("🔍 DEBUG - Content is string, attempting JSON parse...")
        try:
            parsed = json.loads(content)

            # parsed có thể là dict hoặc list → chuẩn hoá về list of dict
            if isinstance(parsed, dict):
                print(f"🔍 DEBUG - Parsed is dict, returning: {parsed}")
                return {"books": [parsed]}
            elif isinstance(parsed, list):
                print(f"🔍 DEBUG - Parsed is list, returning: {parsed}")
                return {"books": parsed}
            else:
                print("❌ Parsed JSON is neither dict nor list")
                return {}

        except Exception as e:
            print(f"❌ JSON parse error: {e}")
            return {}

    # CASE 2: content không phải string → list hoặc dict
    if isinstance(content, dict):
        return {"books": [content]}

    if isinstance(content, list):
        return {"books": content}

    print("❌ Unsupported content type")
    return {}