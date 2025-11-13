from app.services.llm.model import llm, llm_with_tools
from app.services.llm.nodes.state import RAGState

from langchain_core.messages import ToolMessage
system_prompt = ""
with open("prompts/system.md", "r", encoding="utf-8") as f:
    system_prompt = f.read()


def generate_res(state: RAGState):
    messages = state['messages']
    if len(messages) == 0:
        messages = state['history']
    elif isinstance(messages[-1], ToolMessage):
        messages = state['history'] + [messages[-1]]
    else:
        messages = state['history']
    print(f"🔍 DEBUG - Generating response with messages: {len(messages)}")

    response = llm_with_tools.invoke(
        [
            {"role": "system", "content": system_prompt},
        ] + messages
    )
    if response.tool_calls:
        print(f"🔍 DEBUG - Tool calls: {response.tool_calls}")
    return {
        "output": response.content,
        "messages": messages + [response],
        "history": messages + [response]
    }
