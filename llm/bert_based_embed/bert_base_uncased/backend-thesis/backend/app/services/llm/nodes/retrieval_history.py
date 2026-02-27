import asyncio
from datetime import datetime
from app.services.llm.nodes.state import RAGState
from app.core.database import get_db_connection


def retrieval_history(state: RAGState):
    conn = get_db_connection()
    if not conn:
        raise Exception("Database connection failed")
    
    session_id = state['session_id']
    print(f"DEBUG - Session ID 2: {session_id}")

    history = []
    with conn.cursor() as cur:
        cur.execute(
            """
                    SELECT message_type AS role, message_content AS content, created_at
                    FROM chat_messages_rag
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
            (session_id,)
        )
        messages = cur.fetchall()
        if not messages:
            raise Exception("No messages found")
        for message in messages:
            history.append({
                "role": message[0],
                "content": message[1],
                "created_at": message[2] if message[2] else datetime.now()
            })
        history=sorted(history, key=lambda x: x['created_at'])
        return {
            "history": history,
        }
