import asyncio
import json
from app.services.llm.nodes.state import RAGState
from app.services.llm.utils.db import get_db_conn


def save_chat_message(state: RAGState):
    conn = get_db_conn()
    ROLE = "user"
    session_id = state['session_id']
    content = state['input']
    metadata = None
    books = state['books']
    print(f"🔍 DEBUG - Books: {len(books)}")
    if not conn:
        return {}  # continue flow

    try:
        with conn.cursor() as cur:
            message_type = ROLE

            cur.execute(
                """
                INSERT INTO chat_messages_bert_base (session_id, message_type, message_content, intent_data,books_data)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING message_id, created_at
                """,
                (session_id, message_type, content,
                 json.dumps(metadata) if metadata else None,
                 json.dumps(books) if books else None)
            )

            message = cur.fetchone()

            # Update session updated_at
            cur.execute(
                """
                UPDATE chat_sessions_bert_base
                SET updated_at = CURRENT_TIMESTAMP
                WHERE session_id = %s
                """,
                (session_id,)
            )

            conn.commit()

            return {
                "success": True,
                "message": {
                    "message_id": message[0],
                    "session_id": session_id,
                    "role": ROLE,
                    "content": content,
                    "metadata": metadata,
                    "created_at": message[1]
                }
            }

    except Exception as e:
        print(f"❌ Error saving chat message: {e}")
        return {"success": False, "error": str(e)}
    finally:
        conn.close()
