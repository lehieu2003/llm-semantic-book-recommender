import asyncio
from app.services.llm.nodes.state import RAGState
from app.services.llm.utils.db import get_db_conn

def detect_cache(state: RAGState):
    # todo: check cache in database
    cache_found = False
    return {
        "cache_hit": cache_found,
        "output": "Tin nhắn này đã được tìm thấy trong cache"
    }

def check_cache_hit(state: RAGState) -> str:
    cache_hit = state['cache_hit']
    if cache_hit:
        return "cache_hit"
    else:
        return "no_cache_hit"