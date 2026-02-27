from app.services.llm.nodes.state import RAGState
from app.core.database import get_db_connection
import re
from difflib import SequenceMatcher


def normalize_query(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def calculate_similarity(q1: str, q2: str) -> float:
    q1 = normalize_query(q1)
    q2 = normalize_query(q2)
    return SequenceMatcher(None, q1, q2).ratio()


def duplicate_check(state: RAGState):
    conn = get_db_connection()
    if not conn:
        return None  # tiếp tục flow

    session_id = state["session_id"]
    user_message = state["input"]

    WINDOW_MINUTES = 5
    SIMILARITY_THRESHOLD = 0.85

    msg = user_message.lower().strip()

    confirmations = {
        "có", "yes", "y", "đúng", "đúng vậy", "chính xác",
        "ok", "oke", "okay", "ừ"
    }
    negations = {
        "không", "no", "n", "không phải", "sai", "chưa"
    }

    is_confirmation = msg in confirmations
    is_negation = msg in negations

    try:
        with conn.cursor() as cur:

            # =====================================================
            # A. CONFIRM / REJECT FLOW
            # =====================================================
            if is_confirmation or is_negation:
                cur.execute("""
                    SELECT message_content, intent_data
                    FROM chat_messages_rag
                    WHERE session_id = %s
                      AND message_type = 'assistant'
                    ORDER BY created_at DESC
                    LIMIT 1
                """, (session_id,))

                row = cur.fetchone()
                if row:
                    bot_content, bot_metadata = row

                    has_question = (
                        "?" in bot_content or
                        any(k in bot_content.lower() for k in [
                            "bạn có muốn",
                            "bạn muốn",
                            "bạn cần",
                            "có muốn"
                        ])
                    )

                    if has_question:
                        return {
                            "type": "confirmation_response",
                            "confirmed": is_confirmation,
                            "rejected": is_negation,
                            "last_bot_message": bot_content,
                            "last_bot_metadata": bot_metadata
                        }

            # =====================================================
            # B. DUPLICATE QUERY CHECK
            # =====================================================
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
                ORDER BY m1.created_at DESC
                LIMIT 10
            """, (session_id, WINDOW_MINUTES))

            rows = cur.fetchall()

            for user_q, bot_resp, intent_data, ts in rows:
                score = calculate_similarity(user_message, user_q)

                if score >= SIMILARITY_THRESHOLD:
                    return {
                        "type": "duplicate_query",
                        "similarity_score": round(score, 3),
                        "original_query": user_q,
                        "cached_response": bot_resp,
                        "cached_metadata": intent_data,
                        "original_timestamp": ts
                    }

            return None

    except Exception as e:
        print("duplicate_check error:", e)
        return None
    finally:
        conn.close()
