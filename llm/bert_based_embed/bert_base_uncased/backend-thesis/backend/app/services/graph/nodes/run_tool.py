from app.services.graph.utils.llm import search
import asyncio
from app.services.advanced_search_service import get_advanced_search_service
from app.services.graph.nodes.state import RAGState
search_service = get_advanced_search_service()


def run_tool(state: RAGState):
    call = state['tool_call']
    if call['name'] == "semantic_search_books":
        search_query = call['args']['query']
        top_k = call['args']['top_k']
        search_type = call['args']['search_type']
        search_results = asyncio.run(search_service.semantic_search_v2(
            query=search_query,
            limit=top_k,
            threshold=0.5
        ))
        return {"tool_response": search_results}
    if call['name'] == "hybrid_search_books":
        search_query = call['args']['query']
        search_results = asyncio.run(search_service.hybrid_search(
            query=search_query,
            limit=top_k,
            threshold=0.5
        ))
    if call['name'] == "google_search":
        search_query = call['args']['query']
        search_results = search.run(search_query)
        return {"tool_response": search_results}
    else:
        return {"tool_response": "Unknown tool"}
