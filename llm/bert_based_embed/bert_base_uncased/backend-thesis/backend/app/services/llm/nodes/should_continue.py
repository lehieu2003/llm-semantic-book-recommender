

from app.services.llm.nodes.state import RAGState


def should_continue(state: RAGState) -> str:
    messages = state["messages"]
    response = messages[-1]
    if len(response.tool_calls) > 0:
        return "tools"
    return "end"
