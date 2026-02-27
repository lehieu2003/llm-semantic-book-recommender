from app.services.llm.model import tools
from app.services.llm.nodes.state import RAGState
from langgraph.prebuilt import ToolNode

_tool_node = ToolNode(tools)

def tool_node(state: RAGState):
    """
    Wrapper cho ToolNode để increment tool_call_count.
    Giúp tracking số lần gọi tool để tránh vòng lặp vô hạn.
    """
    # Increment counter
    current_count = state.get("tool_call_count", 0)
    print(f"DEBUG - Executing tool call #{current_count + 1}")
    
    # Gọi tool node gốc
    result = _tool_node.invoke(state)
    
    # Thêm counter vào result
    if isinstance(result, dict):
        result["tool_call_count"] = current_count + 1
    
    return result