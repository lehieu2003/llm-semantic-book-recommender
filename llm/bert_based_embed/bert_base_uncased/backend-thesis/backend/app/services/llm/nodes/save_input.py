import asyncio
import datetime
import json
from app.services.llm.nodes.state import RAGState
from app.services.llm.utils.db import get_db_conn

def save_user_input(state: RAGState):
    conn = get_db_conn()
    if not conn:
        raise Exception("Database connection failed")
    session_id = state['session_id']
    print(f"🔍 DEBUG - Session ID: {session_id}")
    user_id = state['user_id']
    content = state['input']
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO chat_messages_bert_base (session_id, message_type, message_content, user_id)
            VALUES (%s, %s, %s, %s)
            RETURNING message_id, created_at
            """,
            (session_id, "user", content, user_id)
        )
        message = cur.fetchone()
        print(f"🔍 DEBUG - Saved user input: {message}")
        conn.commit()
        return {
        
        }
    
def save_assistant_response(state: RAGState):
    conn = get_db_conn()
    if not conn:
        raise Exception("Database connection failed")
    session_id = state['session_id']
    content = state['output']
    user_id = state['user_id']
    books = state['books']
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO chat_messages_bert_base (session_id, message_type, message_content, user_id,books_data)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING message_id, created_at
            """,
            (session_id, "assistant", content, user_id, json.dumps(books) if books else None)
        )
        conn.commit()
        return {}
