

from app.services.llm.nodes.state import RAGState


def should_continue(state: RAGState) -> str:
    messages = state["messages"]
    response = messages[-1]
    print(f"🔍 DEBUG - Checking if should continue with response: {response}")
    if len(response.tool_calls) > 0:
        return "tools"
    return "end"
