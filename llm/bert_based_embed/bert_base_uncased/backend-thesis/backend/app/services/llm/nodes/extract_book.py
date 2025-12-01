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
        print(f"🔍 DEBUG - Content value: {repr(content)}")
        print(f"🔍 DEBUG - Content length: {len(content)}")
        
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

        except json.JSONDecodeError as e:
            print(f"❌ JSON parse error: {e}")
            print(f"❌ Error at position {e.pos}: '{content[max(0, e.pos-5):e.pos+5]}'")
            
            # Try to handle common non-JSON string formats
            if content.strip().startswith('[') and content.strip().endswith(']'):
                print("🔍 DEBUG - Attempting to fix malformed JSON array...")
                try:
                    # Try to fix common issues like single quotes
                    fixed_content = content.replace("'", '"')
                    parsed = json.loads(fixed_content)
                    if isinstance(parsed, list):
                        return {"books": parsed}
                except:
                    pass
            
            return {}
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return {}

    # CASE 2: content không phải string → list hoặc dict
    if isinstance(content, dict):
        return {"books": [content]}

    if isinstance(content, list):
        return {"books": content}

    print("❌ Unsupported content type")
    return {}