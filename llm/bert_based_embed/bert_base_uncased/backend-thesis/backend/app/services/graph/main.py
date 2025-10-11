from langgraph.graph import StateGraph, END, START

from app.services.graph.nodes.llm_decide import llm_decide
from app.services.graph.nodes.run_tool import run_tool
from app.services.graph.nodes.gen_response_from_doc import gen_response_from_doc
from app.services.graph.nodes.state import RAGState


def create_run_tool_node(after_tool_call_node: str, none_tool_call_node: str):
    def route(state):
        if "tool_call" in state:
            print("➡️ Detected tool_call → go to", after_tool_call_node)
            return after_tool_call_node
        else:
            print("🏁 No tool_call → go to", none_tool_call_node)
            return none_tool_call_node
    return route


graph = StateGraph(RAGState)
graph.add_node("llm_decide", llm_decide)
graph.add_node("run_tool", run_tool)
graph.add_node("gen_response_from_doc", gen_response_from_doc)
graph.add_edge(START, "llm_decide")

graph.add_conditional_edges(
    "llm_decide", create_run_tool_node("run_tool", END))

graph.add_edge("run_tool", "gen_response_from_doc")
graph.add_edge("gen_response_from_doc", END)
graph.set_entry_point("llm_decide")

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
