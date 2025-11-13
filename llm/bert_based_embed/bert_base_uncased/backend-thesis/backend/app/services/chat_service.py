import asyncio
import json
import litellm
import psycopg
import re
import traceback
from typing import List, Dict, Any, Optional, Tuple
import logging
from litellm import completion, _turn_on_debug
from app.core.config import settings
from app.services.advanced_search_service import get_advanced_search_service
from app.services.embedding_service import get_embedding_service
from difflib import SequenceMatcher
from langchain_community.utilities import GoogleSearchAPIWrapper
import requests
from bs4 import BeautifulSoup

from app.services.llm.main import agent

logger = logging.getLogger(__name__)

# litellm._turn_on_debug()


class ChatService:
    def get_db_conn(self):
        """Get database connection."""
        try:
            logger.info("🔗 Attempting database connection...")
            conn = psycopg.connect(
                host=settings.DB_HOST,
                dbname=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASS,
                port=settings.DB_PORT
            )
            logger.info("✅ Database connection established successfully")
            return conn
        except Exception as e:
            logger.error(f"❌ Error connecting to DB: {e}")
            print(f"❌ Error connecting to DB: {e}")
            return None

    async def create_chat_history_tables(self):
        return {"success": True}

    async def create_chat_session(self, user_id: str, title: str):
        """Create a new chat session."""
        logger.info(
            f"🆕 Creating new chat session for user_id: {user_id}, title: '{title}'")
        conn = self.get_db_conn()
        if not conn:
            logger.error(
                "❌ Failed to get database connection for creating chat session")
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sessions_bert_base (user_id, title)
                    VALUES (%s, %s)
                    RETURNING session_id, title, created_at
                    """,
                    (user_id, title)
                )

                session = cur.fetchone()
                conn.commit()

                logger.info(
                    f"✅ Chat session created successfully - session_id: {session[0]}")
                return {
                    "success": True,
                    "session": {
                        "session_id": session[0],
                        "title": session[1],
                        "created_at": session[2]
                    }
                }

        except Exception as e:
            logger.error(f"❌ Error creating chat session: {e}")
            print(f"❌ Error creating chat session: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def get_all_chat_sessions(self, user_id: str):
        """Get all chat sessions for a user."""
        logger.info(f"📋 Fetching all chat sessions for user_id: {user_id}")
        conn = self.get_db_conn()
        if not conn:
            logger.error(
                "❌ Failed to get database connection for fetching chat sessions")
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT session_id, title, created_at, updated_at
                    FROM chat_sessions_bert_base
                    WHERE user_id = %s
                    ORDER BY updated_at DESC
                    """,
                    (user_id,)
                )

                sessions_data = cur.fetchall()
                sessions = []

                for session in sessions_data:
                    sessions.append({
                        "session_id": session[0],
                        "title": session[1],
                        "created_at": session[2],
                        "updated_at": session[3]
                    })

                logger.info(
                    f"✅ Retrieved {len(sessions)} chat sessions for user_id: {user_id}")
                return {
                    "success": True,
                    "sessions": sessions
                }

        except Exception as e:
            logger.error(f"❌ Error getting chat sessions: {e}")
            print(f"❌ Error getting chat sessions: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def get_chat_history(self, session_id: str, user_id: str):
        """Get chat history for a session."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                # Get session info
                cur.execute(
                    """
                    SELECT session_id, title, created_at, updated_at
                    FROM chat_sessions_bert_base
                    WHERE session_id = %s AND user_id = %s
                    """,
                    (session_id, user_id)
                )

                session_data = cur.fetchone()
                if not session_data:
                    return {"success": False, "error": "Chat session not found"}

                session = {
                    "session_id": session_data[0],
                    "title": session_data[1],
                    "created_at": session_data[2],
                    "updated_at": session_data[3]
                }

                # Get messages
                cur.execute(
                    """
                    SELECT message_id, message_type AS role, message_content AS content, books_data AS metadata, created_at
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
                    (session_id,)
                )

                messages_data = cur.fetchall()
                messages = []

                for message in messages_data:
                    message_data = {
                        "message_id": message[0],
                        "role": message[1],
                        "content": message[2],
                        "metadata": message[3],
                        "created_at": message[4]
                    }
                    messages.append(message_data)

                return {
                    "success": True,
                    "session": session,
                    "messages": messages
                }

        except Exception as e:
            print(f"❌ Error getting chat history: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def save_chat_message(self, session_id: str, role: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                message_type = role

                cur.execute(
                    """
                    INSERT INTO chat_messages_bert_base (session_id, message_type, message_content, intent_data)
                    VALUES (%s, %s, %s, %s)
                    RETURNING message_id, created_at
                    """,
                    (session_id, message_type, content,
                     json.dumps(metadata) if metadata else None)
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
                        "role": role,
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

    async def update_session_title(self, session_id: str, title: str, user_id: str):
        """Update chat session title."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE chat_sessions_bert_base
                    SET title = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE session_id = %s AND user_id = %s
                    RETURNING session_id, title, updated_at
                    """,
                    (title, session_id, user_id)
                )

                session = cur.fetchone()
                if not session:
                    return {"success": False, "error": "Chat session not found"}

                conn.commit()

                return {
                    "success": True,
                    "session": {
                        "session_id": session[0],
                        "title": session[1],
                        "updated_at": session[2]
                    }
                }

        except Exception as e:
            print(f"❌ Error updating session title: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def delete_chat_session(self, session_id: str, user_id: str):
        """Delete a chat session."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM chat_sessions_bert_base
                    WHERE session_id = %s AND user_id = %s
                    RETURNING session_id
                    """,
                    (session_id, user_id)
                )

                session = cur.fetchone()
                if not session:
                    return {"success": False, "error": "Chat session not found"}

                conn.commit()

                return {
                    "success": True,
                    "message": "Chat session deleted successfully"
                }

        except Exception as e:
            print(f"❌ Error deleting chat session: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    async def clear_chat_history(self, session_id: str, user_id: str):
        """Clear chat history for a session."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            with conn.cursor() as cur:
                # Check if session exists
                cur.execute(
                    """
                    SELECT session_id
                    FROM chat_sessions_bert_base
                    WHERE session_id = %s AND user_id = %s
                    """,
                    (session_id, user_id)
                )

                if not cur.fetchone():
                    return {"success": False, "error": "Chat session not found"}

                # Delete all messages
                cur.execute(
                    """
                    DELETE FROM chat_messages_bert_base
                    WHERE session_id = %s
                    """,
                    (session_id,)
                )

                conn.commit()

                return {
                    "success": True,
                    "message": "Chat history cleared successfully"
                }

        except Exception as e:
            print(f"❌ Error clearing chat history: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    # Similar Query Detection Functions
    def _normalize_query(self, query: str) -> str:
        import re
        # Remove punctuation, extra spaces, lowercase
        normalized = re.sub(r'[^\w\s]', '', query.lower().strip())
        normalized = re.sub(r'\s+', ' ', normalized)
        return normalized
    
    async def process_chat_message_with_rag(
        self,
        session_id: str,
        user_id: str,
        user_message: str,
        use_rag: bool = True
    ) -> Dict[str, Any]:
        logger.info(
            f"💬 Processing chat message - session_id: {session_id}, user_id: {user_id}, use_rag: {use_rag}")
        logger.info(
            f"📝 User message: '{user_message[:100]}{'...' if len(user_message) > 100 else ''}'")
        state = {
            "input": user_message,
            "session_id": session_id,
            "user_id": user_id,
            "messages": [],
            "history": [],
            "books": [],
        }
        result = agent.invoke(state)
        return {
            "success": False if result["error_message"] or result["is_dangerous_input"] else True,
            "user_message": user_message,
            "books": result["books"],
            "bot_message": result["output"],
            "context": {
                "confirmation_handled": True,
                "rag_enabled": use_rag,
                "reason": result["error_message"] or result["is_dangerous_input"],
                "blocked_system_query": result["is_dangerous_input"],
            }
        }

# Dependency to inject the ChatService
def get_chat_service():
    """
    Dependency for injecting the ChatService.
    """
    return ChatService()


if __name__ == "__main__":
    chat_service = get_chat_service()
    result =asyncio.run(chat_service.process_chat_message_with_rag(
        session_id="5acd12d4-30df-412f-b408-eb42bebc37d4",
        user_id="c2413c55-7394-41d3-9f04-73d75c365763",
        user_message="5 Cuốn sách có chủ đề giống harry potter",
        use_rag=True
    ))
    print(result)