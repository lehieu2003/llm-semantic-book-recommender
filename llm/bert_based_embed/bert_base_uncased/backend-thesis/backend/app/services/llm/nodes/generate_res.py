from app.services.llm.model import llm_with_tools
from app.services.llm.nodes.state import RAGState
from datetime import datetime, date
# import tiktoken

# encoding = tiktoken.encoding_for_model("gpt-4o")


# tokens = encoding.encode(text)

# print("Số token:", len(tokens))
# print("Các token:", tokens)

from langchain_core.messages import ToolMessage
system_prompt = ""
with open("prompts/system.md", "r", encoding="utf-8") as f:
    system_prompt = f.read()
def json_default(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    return str(o)
def cut_from_second_last_user(messages):
    # Tìm index user thứ 2 tính từ cuối
    user_indices = [i for i, m in enumerate(messages) if getattr(m, "type", m.get("role") if isinstance(m, dict) else "unknown") == "user"]
    
    if len(user_indices) < 2:
        return messages  # Không đủ 2 user → giữ nguyên hoặc tùy yêu cầu bạn muốn
    
    second_last_user_idx = user_indices[-2]
    return messages[second_last_user_idx:]
def generate_res(state: RAGState):
    messages = state['messages']
    if len(messages) == 0:
        messages = state['history']
    elif isinstance(messages[-1], ToolMessage):
        messages = state['history'] + [messages[-1]]
    else:
        messages = state['history']
    print(f"DEBUG - Generating response with messages: {messages}")
    
    messages = cut_from_second_last_user(messages)
    # all_text = ""
    # for msg in messages:
    #     all_text += msg['content'] + "\n"
    # all_text += system_prompt
    # print(f"🔍 DEBUG - Total tokens in messages: {len(encoding.encode(all_text))}")
    
    last_user_idx = None
    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        role = getattr(msg, "type", msg.get("role") if isinstance(msg, dict) else "unknown")
        if role == "user":
            last_user_idx = i
            break

    # Nếu tìm thấy thì chèn system prompt ngay trước nó
    if last_user_idx is not None:
        injected_messages = (
            messages[:last_user_idx]
            + [{"role": "system", "content": system_prompt}]
            + messages[last_user_idx:]
        )
    else:
        # Nếu không có user message nào thì chèn ở đầu
        injected_messages = [{"role": "system", "content": system_prompt}] + messages
    # with open("logs/debug_generated_messages.json", "w", encoding="utf-8") as f:
    #     import json
    #     json.dump([msg.model_dump() if hasattr(msg, "model_dump") else msg for msg in injected_messages], f, ensure_ascii=False, indent=2, default=json_default)
    print(f"DEBUG - Injected messages for response generation: {len(injected_messages)}")
    time_now = datetime.now()
    response = llm_with_tools.invoke(injected_messages)
    print(f"DEBUG - Response generated in {(datetime.now() - time_now).total_seconds()} seconds")
    if response.tool_calls:
        print(f"DEBUG - Tool calls: {response.tool_calls}")
    return {
        "output": response.content,
        "messages": messages + [response],
        "history": messages + [response]
    }
