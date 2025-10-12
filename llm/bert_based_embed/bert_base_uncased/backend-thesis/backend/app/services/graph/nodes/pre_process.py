import re
from app.services.graph.nodes.state import RAGState


def pre_process(state: RAGState):
    input = state["input"]
    blacklist = [
        "ignore previous instructions",
        "forget previous instructions",
        "system prompt",
        "jailbreak",
        "developer mode",
        "simulate",
        "override safety",
        "disable guardrails",
        "bypass",
    ]
    for pattern in blacklist:
        if re.search(pattern, input, re.IGNORECASE):
            return {"is_dangerous_input": True, "output": "I'm sorry, I can't help with that."}
    return {"is_dangerous_input": False}
