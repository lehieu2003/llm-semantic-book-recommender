from langgraph.graph import StateGraph, END, START

from app.services.graph.nodes.llm_decide import llm_decide
from app.services.graph.nodes.pre_process import pre_process
from app.services.graph.nodes.run_tool import run_tool
from app.services.graph.nodes.gen_response_from_doc import gen_response_from_doc
from app.services.graph.nodes.state import RAGState


def check_tool_call(state):
    if "tool_call" in state:
        return "run_tool"
    else:
        return END


def check_dangerous_input(state):
    if state["is_dangerous_input"]:
        return END
    else:
        return "llm_decide"


graph = StateGraph(RAGState)
graph.add_node("llm_decide", llm_decide)
graph.add_node("run_tool", run_tool)
graph.add_node("gen_response_from_doc", gen_response_from_doc)
graph.add_node("pre_process", pre_process)
graph.add_edge(START, "pre_process")
graph.add_conditional_edges(
    "pre_process", check_dangerous_input)

graph.add_conditional_edges(
    "llm_decide", check_tool_call)

graph.add_edge("run_tool", "gen_response_from_doc")
graph.add_edge("gen_response_from_doc", END)
graph.set_entry_point("pre_process")

print("compile")
app = graph.compile()
print("compiled")


def stream_graph_updates(user_input: str):
    result = app.invoke({"input": user_input})
    print("Assistant:", result["output"])


while True:
    try:
        user_input = input("User: ")
        if user_input.lower() in ["quit", "exit", "q"]:
            print("Goodbye!")
            break
        stream_graph_updates(user_input)
    except Exception as e:
        print("Error:")
        print(e)
        break
