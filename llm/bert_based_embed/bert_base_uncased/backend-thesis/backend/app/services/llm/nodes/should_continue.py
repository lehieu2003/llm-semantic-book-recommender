from app.services.llm.nodes.state import RAGState

def should_continue(state: RAGState) -> str:
    """
    Kiểm tra xem có nên tiếp tục gọi tools hay kết thúc.
    Giới hạn số lần gọi tool để tránh vòng lặp vô hạn.
    """
    # Giới hạn số lần gọi tool tối đa là 3
    MAX_TOOL_CALLS = 3
    tool_call_count = state.get("tool_call_count", 0)
    
    if tool_call_count >= MAX_TOOL_CALLS:
        print(f"⚠️ Reached maximum tool calls ({MAX_TOOL_CALLS}). Stopping.")
        return "end"
    
    messages = state["messages"]
    response = messages[-1]
    print(f"DEBUG - Checking if should continue with response: {response}")
    print(f"DEBUG - Tool call count: {tool_call_count}/{MAX_TOOL_CALLS}")
    
    if len(response.tool_calls) > 0:
        print(f"DEBUG - Tool calls detected: {len(response.tool_calls)} calls")
        return "tools"
    
    return "end"
