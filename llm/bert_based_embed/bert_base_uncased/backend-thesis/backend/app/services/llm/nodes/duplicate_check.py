import asyncio
from difflib import SequenceMatcher
from app.services.llm.nodes.state import RAGState
from app.services.llm.utils.db import get_db_conn


def _calculate_similarity(self, query1: str, query2: str) -> float:
    """Calculate similarity between two queries"""
    norm_q1 = self._normalize_query(query1)
    norm_q2 = self._normalize_query(query2)
    return SequenceMatcher(None, norm_q1, norm_q2).ratio()


def duplicate_check(state: RAGState):
    conn = get_db_conn()
    if not conn:
        return {}  # continue flow
    session_id = state['session_id']
    user_message = state['input']
    WINDOW_MINUTES = 5
    SIMILARITY_THRESHOLD = 0.85
    # Check if message is a short confirmation/affirmation
    message_lower = user_message.lower().strip()
    is_confirmation = message_lower in [
        "có", "yes", "y", "đúng", "đúng vậy", "chính xác", "ok", "ừ", "oke", "okay"]
    is_negation = message_lower in [
        "không", "no", "n", "không phải", "sai", "chưa"]

    try:
        with conn.cursor() as cur:
            # First check if this is a response to a question from the bot
            if is_confirmation or is_negation:
                # Get the last bot message to see if it contains a question
                cur.execute("""
                    SELECT message_content, intent_data
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                        AND message_type = 'assistant'
                        AND created_at = (
                        SELECT MAX(created_at)
                        FROM chat_messages_bert_base
                        WHERE session_id = %s
                            AND message_type = 'assistant'
                        )
                """, (session_id, session_id))

                last_bot_message = cur.fetchone()
                if last_bot_message:
                    bot_content = last_bot_message[0]
                    bot_metadata = last_bot_message[1]

                    # Check if the last bot message ended with a question
                    has_question = any(marker in bot_content.lower() for marker in [
                        "?", "bạn có muốn", "bạn muốn", "có muốn", "bạn có cần", "bạn cần"
                    ])

                    if has_question:
                        return {
                            "is_confirmation_response": True,
                            "confirmed": is_confirmation,
                            "rejected": is_negation,
                            "last_bot_message": bot_content,
                            "last_bot_metadata": bot_metadata
                        }

            # Regular similar query check
            cur.execute("""
                SELECT 
                    m1.message_content,
                    m2.message_content as bot_response,
                    m2.intent_data,
                    m1.created_at
                FROM chat_messages_bert_base m1
                LEFT JOIN chat_messages_bert_base m2 ON m1.session_id = m2.session_id 
                    AND m2.created_at > m1.created_at 
                    AND m2.message_type = 'assistant'
                    AND m2.created_at = (
                        SELECT MIN(created_at) 
                        FROM chat_messages_bert_base 
                        WHERE session_id = m1.session_id 
                        AND message_type = 'assistant' 
                        AND created_at > m1.created_at
                    )
                WHERE m1.session_id = %s 
                    AND m1.message_type = 'user'
                    AND m1.created_at >= NOW() - INTERVAL '%s minutes'
                ORDER BY m1.created_at DESC
                LIMIT 10
            """, (session_id, WINDOW_MINUTES))

            results = cur.fetchall()

            # Check similarity with each previous query
            for result in results:
                previous_query = result[0]
                similarity = _calculate_similarity(
                    user_message, previous_query)

                if similarity >= SIMILARITY_THRESHOLD:
                    return {
                        "duplicate_found": True,
                        "similarity_score": similarity,
                        "original_query": result[0],
                        "cached_response": result[1],
                        "cached_metadata": result[2],
                        "original_timestamp": result[3]
                    }

            return None

    except Exception as e:
        print(f"Error checking similar queries: {e}")
        return None
    finally:
        conn.close()
