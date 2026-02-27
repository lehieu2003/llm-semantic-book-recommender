from app.services.llm.nodes.state import RAGState
from app.core.database import get_db_connection
import re
from difflib import SequenceMatcher


def normalize_query(text: str) -> str:
    """Normalize text for similarity comparison"""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def calculate_similarity(q1: str, q2: str) -> float:
    """Calculate similarity score between two queries"""
    q1 = normalize_query(q1)
    q2 = normalize_query(q2)
    return SequenceMatcher(None, q1, q2).ratio()


def detect_cache(state: RAGState):
    """
    Check if the current query is a duplicate of a recent query.
    Returns cache_hit=True if a similar query was found recently.
    """
    conn = get_db_connection()
    if not conn:
        return {
            "cache_hit": False,
            "output": None
        }

    session_id = state["session_id"]
    user_message = state["input"]

    WINDOW_MINUTES = 5
    SIMILARITY_THRESHOLD = 0.85

    # raise NotImplementedError("detect_cache is currently disabled.")

    try:
        with conn.cursor() as cur:
            # =====================================================
            # CHECK FOR DUPLICATE QUERIES
            # =====================================================
            # Loại trừ message vừa mới được lưu (trong vòng 3 giây gần đây)
            # để tránh so sánh query hiện tại với chính nó
            cur.execute("""
                SELECT 
                    m1.message_content AS user_query,
                    m2.message_content AS bot_response,
                    m2.intent_data,
                    m1.created_at
                FROM chat_messages_rag m1
                LEFT JOIN chat_messages_rag m2
                  ON m1.session_id = m2.session_id
                 AND m2.message_type = 'assistant'
                 AND m2.created_at > m1.created_at
                 AND m2.created_at = (
                     SELECT MIN(created_at)
                     FROM chat_messages_rag
                     WHERE session_id = m1.session_id
                       AND message_type = 'assistant'
                       AND created_at > m1.created_at
                 )
                WHERE m1.session_id = %s
                  AND m1.message_type = 'user'
                  AND m1.created_at >= NOW() - (%s * INTERVAL '1 minute')
                  AND m1.created_at < NOW() - INTERVAL '3 seconds'
                ORDER BY m1.created_at DESC
                LIMIT 10
            """, (session_id, WINDOW_MINUTES))

            rows = cur.fetchall()

            # Check each previous query for similarity
            for user_q, bot_resp, intent_data, ts in rows:
                score = calculate_similarity(user_message, user_q)

                if score >= SIMILARITY_THRESHOLD:
                    # Found a duplicate query, return cached response
                    print(f"Cache hit! Similarity: {score:.3f} - Original: '{user_q}'")
                    return {
                        "cache_hit": True,
                        "output": bot_resp if bot_resp else "Tôi đã trả lời câu hỏi tương tự trước đó.",
                        "similarity_score": round(score, 3),
                        "original_query": user_q,
                        "cached_metadata": intent_data,
                        "original_timestamp": ts
                    }

            # No cache found
            print(f"No cache found for query: '{user_message}'")
            
            return {
                "cache_hit": False,
                "output": None
            }
            
            

    except Exception as e:
        print(f"Error in detect_cache: {e}")
        
        return {
            "cache_hit": False,
            "output": None,
            "error": str(e)
        }
    finally:
        conn.close()

def check_cache_hit(state: RAGState) -> str:
    cache_hit = state['cache_hit']
    if cache_hit:
        return "cache_hit"
    else:
        return "no_cache_hit"