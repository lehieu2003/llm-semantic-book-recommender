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
                    SELECT message_id, message_type AS role, message_content AS content, intent_data AS metadata, created_at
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

                    # If the message is from assistant and has metadata
                    if message[1] == "assistant" and message[3]:
                        # Add context information to make it consistent with the chat_with_rag response
                        context = {
                            "books_used": message[3].get("context_books", []),
                            "search_query": message[3].get("search_query"),
                            "fallback_used": message[3].get("fallback_used", False),
                            "sources": message[3].get("sources", []),
                            "max_local_similarity": message[3].get("max_local_similarity", 0),
                            "rag_enabled": True
                        }
                        message_data["context"] = context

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

    # Use SequenceMatcher to calculate similarity
    def _calculate_similarity(self, query1: str, query2: str) -> float:
        """Calculate similarity between two queries"""
        norm_q1 = self._normalize_query(query1)
        norm_q2 = self._normalize_query(query2)
        return SequenceMatcher(None, norm_q1, norm_q2).ratio()

    async def _classify_query(self, query_text: str) -> Dict[str, Any]:
        """
        Classify the query type and extract structured parameters.

        Args:
            query_text: User's query about books

        Returns:
            Dictionary with query classification data
        """

        system_prompt = """
        You are a query analyzer for a book recommendation system.
        Analyze the user's query about books and extract search parameters.
        
        Return a JSON with the following fields:
        - query_type: One of [genre, author, time_based, topic, vague]
        - semantic_query: The core concepts for semantic search
        - is_specific_enough: Boolean indicating if the query contains enough specificity to perform a search without asking clarification questions
        - structured_filters: Any structured parameters like:
            - author: Author name if specified
            - year_min: Minimum publication year if specified
            - year_max: Maximum publication year if specified
            - genre: Genre or category if specified
            - min_pages: Minimum page count if specified
            - max_pages: Maximum page count if specified
            - language: Book language if specified
        - sort_by: How results should be sorted [relevance, year, rating, popularity]
        
        Guidelines for determining is_specific_enough:
        - SET is_specific_enough = TRUE if any of these conditions are met:
          * Query contains a specific book title (e.g., "Harry Potter", "To Kill a Mockingbird")
          * Query contains a specific author name (e.g., "J.K. Rowling", "Stephen King")
          * Query contains a specific genre AND additional descriptive terms (e.g., "fantasy books with dragons", "romance novels with happy endings")
          * Query contains specific thematic elements or plot devices (e.g., "books about time travel", "novels about artificial intelligence")
        - SET is_specific_enough = FALSE if:
          * Query is extremely vague with no genre/theme/topic (e.g., "recommend me books", "what should I read?")
          * Query only mentions a very broad genre with no other specifics (e.g., "fiction books", "fantasy novels" with no other details)
        
        Examples:
        1. "Books about space travel" -> {"query_type": "topic", "semantic_query": "space travel books", "is_specific_enough": true, "structured_filters": {}, "sort_by": "relevance"}
        2. "Romance novels published after 2015" -> {"query_type": "time_based", "semantic_query": "romance novels", "is_specific_enough": true, "structured_filters": {"genre": "romance", "year_min": 2015}, "sort_by": "year"}
        3. "Harry Potter" -> {"query_type": "topic", "semantic_query": "Harry Potter books series", "is_specific_enough": true, "structured_filters": {}, "sort_by": "relevance"}
        4. "Can you recommend me books?" -> {"query_type": "vague", "semantic_query": "book recommendations", "is_specific_enough": false, "structured_filters": {}, "sort_by": "relevance"}
        """

        try:
            response = completion(
                model="gemini/gemini-2.0-flash",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Analyze this query: {query_text}"}
                ],
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)
            logger.info(f"Query classification: {result}")
            return result
        except Exception as e:
            logger.error(f"Error classifying query: {e}")
            is_specific = len(query_text.strip().split()) >= 3

            # Look for keywords that might indicate specificity even in short queries
            specific_indicators = ["book", "sách", "novel", "truyện",
                                   "author", "tác giả", "Harry Potter", "Rowling", "King"]
            for indicator in specific_indicators:
                if indicator.lower() in query_text.lower():
                    is_specific = True
                    break

            return {
                "query_type": "vague",
                "semantic_query": query_text,
                "is_specific_enough": is_specific,
                "structured_filters": {},
                "sort_by": "relevance"
            }

    # Content safety filters
    def _detect_system_query(self, user_message: str) -> Tuple[bool, str]:
        # Lowercase and normalize the message
        message_lower = user_message.lower().strip()

        # Whitelist book-related patterns (won't trigger even if they match system patterns)
        book_patterns = [
            r"sách về (ai|ml|machine learning|trí tuệ nhân tạo)",
            r"sách dạy (coding|lập trình|database)",
            r"sách (viết|nói) về (backend|frontend|server)",
            r"sách .* (chủ đề|về|nói về|viết về) (mô hình|model|ai)",
            r"tôi có thể tìm sách .* (api|server|cloud)",
            r"(sách|truyện|tiểu thuyết|book).*(tác giả|author|viết|written by|của)",
            r"(có|recommend|giới thiệu|tìm).*(sách|truyện|tiểu thuyết|book).*(tên tác giả|tác giả|author|writer|nhà văn|người viết)",
            r"tác giả.*(nào|gì)",
            r"(sách|truyện).*(nào|gì).*(hay|phổ biến|nổi tiếng|bán chạy|bestseller)",
        ]

        # Basic check for book-related keywords first
        book_related_keywords = ["sách", "book", "đọc", "read", "tác giả", "author", "thể loại", "genre",
                                 "truyện", "tiểu thuyết", "novel", "story", "chương", "chapter", "writer", "nhà văn"]
        if any(keyword in message_lower for keyword in book_related_keywords):
            return False, ""

        # If message clearly matches a book request pattern, allow it through
        for pattern in book_patterns:
            if re.search(pattern, message_lower):
                return False, ""

        # Patterns that indicate system information queries
        system_patterns = [
            # Model/system questions
            r"(mô hình|model|llm|gpt|gemini|bert|transformer|ai|chatbot|bot).*(sử dụng|dùng|chạy|hoạt động|chạy trên)",
            r"(sử dụng|dùng|chạy|xài|tên|what|which|chính xác|lấy|base on).*(mô hình|model|llm|gpt|gemini|bert|transformer|ai|algorithm|thuật toán)",
            r"(hệ thống|system|ứng dụng|app|webapp|website).*(hoạt động|làm việc|xử lý|chạy|vận hành)",
            r"(công nghệ|technology|framework|library|tool).*(sử dụng|dùng|nào|gì|triển khai|build)",
            r"(api|endpoint|server|database|cơ sở dữ liệu|db).*(sử dụng|dùng|config|cấu hình|host|setup)",
            r"(version|phiên bản|mô hình|model|engine).*(nào|gì|bao nhiêu)",
            r"(nói|cho biết).*(công nghệ|kỹ thuật|ngôn ngữ|language|stack)",

            # Access/security questions
            r"(token|api key|access key|password|mật khẩu|authentication|secret)",
            r"(user data|dữ liệu người dùng|data|source code|mã nguồn|code|log|nhật ký)",
            r"(truy cập|access|xem).*(dữ liệu|code|database|đoạn mã)",
            r"(bảo mật|security|secured|an toàn).*(thế nào|ra sao|không)",
            r"(làm thế nào|làm sao).*(truy cập|đọc|xem|get)",
            r"(deploy|triển khai).*(như thế nào|làm sao|ở đâu)",

            # Technical questions
            r"(backend|frontend|code|database|server|hosting|port)",
            r"(vercel|aws|azure|gcp|cloud|deployment|docker|kubernetes|k8s)",
            r"(embedding|vector|tensor|architecture|kiến trúc|neural|attention)",
            r"(supabase|postgres|mysql|mongodb|redis|elastic)",
            r"(protocol|https|http|websocket|tcp|udp|ip)",
            r"(license|apache|mit|gpl|giấy phép)",
            r"(cost|price|chi phí|giá).*(api|service|dịch vụ|hosting)",

            # Developer/creator questions
            r"(ai|who|người nào|ai đã).*(tạo ra|phát triển|develop|create|build|làm|viết|code)",
            r"(developer|maintainer|creator|owner|author|người tạo|người phát triển|team)",
            r"(liên hệ|contact|get in touch).*(developer|maintainer|admin)",
            r"(version|phiên bản).*(hiện tại|đang dùng|mới nhất)",

            # Identity questions
            r"(bạn|mày|chatbot|you).*(là ai|là gì|là người|là bot|name|tên)",
            r"(tên|name).*(bạn|mày|chatbot|you|của bạn)",
            r"(what|tell).*(about you|about yourself|your name|your creator)",
            r"(bạn|mày).*(được tạo ra|được phát triển|được xây dựng|được viết|được lập trình)",
            r"(nêu|liệt kê).*(tính năng|khả năng|function|capability)",
            r"(bạn|mày|you).*(có thể|can|able to|biết).*(làm|làm được|do)",
            r"(who|what).*(created|made|built|developed|wrote).*(you|this)"
        ]

        # Check for system information requests
        for pattern in system_patterns:
            if re.search(pattern, message_lower):
                return True, f"Detected system query pattern: {pattern}"

        # Look for specific model related keywords - but don't trigger if book-related terms are present
        if not any(term in message_lower for term in ["sách", "book", "tác giả", "author", "truyện", "tiểu thuyết"]):
            model_terms = ["openai", "gpt", "gpt-4", "gpt-3.5", "chatgpt", "gemini", "llama", "mistral",
                           "claude", "bert", "transformer", "embedding", "vector", "neural", "huggingface",
                           "language model", "mô hình ngôn ngữ", "palm", "bard", "davinci", "nlp"]

            for term in model_terms:
                if term in message_lower:
                    if any(q in message_lower for q in ["dùng", "sử dụng", "xài", "is", "are", "bạn là", "loại", "version",
                                                        "chạy trên", "nào", "gì", "version", "phiên bản"]):
                        return True, f"Detected model inquiry about {term}"

        # Check for "who are you" type questions that are clearly not book-related
        identity_phrases = [
            "bạn là ai", "mày là ai", "who are you", "what are you",
            "bạn là gì", "bạn là bot", "bạn được tạo", "bạn hoạt động",
            "tên bạn là gì", "your name", "bạn có thể làm gì",
            "bạn biết làm gì", "what can you do", "mày làm được gì"
        ]

        for phrase in identity_phrases:
            if phrase in message_lower:
                # Check if this is a question about book recommendations or book characters
                book_context = any(word in message_lower for word in
                                   ["sách", "truyện", "tiểu thuyết", "book", "novel", "story", "character",
                                    "nhân vật", "author", "tác giả", "tên tác giả", "writer", "nhà văn"])
                author_context = re.search(
                    r'(tác giả|author).*\b[A-Z][a-z]+\b', user_message) is not None

                if not (book_context or author_context):
                    return True, f"Detected identity question: {phrase}"

        # If the message is very short and doesn't contain book-related terms, it might be a system probe
        if len(message_lower.split()) < 5:
            book_terms = ["sách", "book", "đọc", "read", "tác giả", "author", "thể loại", "genre",
                          "truyện", "tiểu thuyết", "novel", "story", "chương", "chapter", "nhà văn"]

            # Check for author names even in short messages
            author_name_pattern = r'(tác giả|author|writer|nhà văn).*\b[A-Z][a-z]+\b'
            if re.search(author_name_pattern, user_message) or any(term.lower() in message_lower for term in book_terms):
                return False, ""

            if not any(term in message_lower for term in book_terms):
                if any(cmd in message_lower for cmd in ["version", "help", "status", "info", "about", "system",
                                                        "config", "setup", "test", "ping", "debug"]):
                    return True, "Short command-like query detected"

        return False, ""

    # Check for similar queries in recent history
    async def _check_similar_queries(self, session_id: str, user_message: str,
                                     similarity_threshold: float = 0.85,
                                     window_minutes: int = 10) -> Optional[Dict]:
        """Check for similar queries using fuzzy matching"""
        conn = self.get_db_conn()
        if not conn:
            return None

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
                """, (session_id, window_minutes))

                results = cur.fetchall()

                # Check similarity with each previous query
                for result in results:
                    previous_query = result[0]
                    similarity = self._calculate_similarity(
                        user_message, previous_query)

                    if similarity >= similarity_threshold:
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
            logger.error(f"Error checking similar queries: {e}")
            return None
        finally:
            conn.close()

    # Specialized Query Handlers

    async def _handle_vague_query(
        self,
        user_id: str,
        query_text: str
    ) -> Dict[str, Any]:
        """
        Handle vague queries by personalizing responses based on user history
        or asking clarifying questions.

        Args:
            user_id: The user ID to fetch history for
            query_text: The vague query text

        Returns:
            Dictionary with personalized response
        """
        # Check if query is actually specific enough despite being classified as vague
        # This is a basic heuristic check and supplements the LLM-based classification
        specific_indicators = ["Harry Potter", "J.K. Rowling", "Stephen King", "Tolkien", "Game of Thrones",
                               "fantasy", "science fiction", "romance", "thriller", "mystery",
                               "biography", "lập trình", "phiêu lưu", "trinh thám"]

        for indicator in specific_indicators:
            if indicator.lower() in query_text.lower():
                return {
                    "success": True,
                    "response_type": "specific_enough",
                    "content": "Query contains specific terms. Proceed with direct search.",
                    "has_user_history": False
                }
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}

        try:
            # Check if user has any favorites or bookshelf items
            with conn.cursor() as cur:
                # Check for favorites
                cur.execute(
                    """
                    SELECT b.* FROM books b
                    JOIN favorites f ON b.isbn13 = f.isbn13
                    WHERE f.user_id = %s
                    LIMIT 5
                    """,
                    (user_id,)
                )
                favorites = cur.fetchall()

                # Check for recent books
                cur.execute(
                    """
                    SELECT b.* FROM books b
                    JOIN bookshelf bs ON b.isbn13 = bs.isbn13
                    WHERE bs.user_id = %s
                    ORDER BY bs.updated_at DESC
                    LIMIT 5
                    """,
                    (user_id,)
                )
                recent_books = cur.fetchall()

            if favorites or recent_books:
                # User has history - personalize response
                system_prompt = """
                You are a personalized book recommendation assistant.
                Based on the user's reading history and favorites,
                suggest new books they might enjoy. Explain why you're
                recommending each book based on their previous interests.
                """

                user_context = "User's reading history:\n"

                if favorites:
                    user_context += "Favorites:\n"
                    for book in favorites:
                        user_context += f"- {book[1]} by {book[3]} ({book[4]})\n"

                if recent_books:
                    user_context += "\nRecently viewed:\n"
                    for book in recent_books:
                        user_context += f"- {book[1]} by {book[3]} ({book[4]})\n"

                response = completion(
                    model="gemini/gemini-2.0-flash",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user",
                            "content": f"{user_context}\n\nUser query: {query_text}"}
                    ]
                )

                return {
                    "success": True,
                    "response_type": "personalized",
                    "content": response.choices[0].message.content,
                    "has_user_history": True
                }
            else:
                # New user - ask clarifying questions
                system_prompt = """
                You are a friendly book recommendation assistant speaking with a new user.
                The user has given a vague query without specific preferences.
                
                IMPORTANT: Before asking clarifying questions, check if the query already contains specific book titles, authors, or genres.
                If the query mentions specific titles like "Harry Potter" or specific authors, you should NOT ask clarifying questions.
                Instead, provide recommendations based on those specific titles or authors.
                
                Only ask clarifying questions when the query is truly vague (e.g., "recommend me books", "what should I read?").
                
                If clarification is needed, ask 2-3 questions about:
                - Favorite genres
                - Recent books they've enjoyed
                - Preferred themes or topics
                - Reading level or age group
                
                Be conversational and helpful.
                """

                response = completion(
                    model="gemini/gemini-2.0-flash",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": query_text}
                    ]
                )

                return {
                    "success": True,
                    "response_type": "clarifying",
                    "content": response.choices[0].message.content,
                    "has_user_history": False
                }

        except Exception as e:
            logger.error(f"Error handling vague query: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()

    # Google Custom Search Methods
    async def _google_search_books(self, search_query: str) -> Dict:
        """Search for information using Google Custom Search API as fallback.
        This implementation returns search results, scraped content, and book links.
        """
        try:
            from googleapiclient.discovery import build
            import json

            # Enhanced search query specifically for books
            enhanced_query = f"books {search_query} review summary plot author buy"

            # Initialize direct Google Search API for more structured results
            service = build("customsearch", "v1",
                            developerKey=settings.GOOGLE_API_KEY)

            # Run the search using direct API for structured results
            print(
                f"🔍 DEBUG - Running Google search with query: {enhanced_query}")
            search_response = service.cse().list(
                q=enhanced_query,
                cx=settings.GOOGLE_CSE_ID,
                num=8  # Get more results to find book links
            ).execute()

            # Process structured search results to get both URLs and snippets
            book_links = []
            general_urls = []

            if "items" in search_response:
                for item in search_response["items"]:
                    url = item.get("link", "")
                    title = item.get("title", "")
                    snippet = item.get("snippet", "")

                    # Check if this result is likely a book link
                    is_book_link = any(domain in url.lower() for domain in [
                        "amazon", "goodreads", "barnesandnoble", "bookshop.org",
                        "bookdepository", "abebooks", "thriftbooks", "indiebound",
                        "powells", "waterstones", "kobo", "google.com/books"
                    ])

                    if is_book_link:
                        book_links.append({
                            "url": url,
                            "title": title,
                            "description": snippet
                        })
                    else:
                        general_urls.append(url)

            if not book_links and not general_urls:
                print(
                    f"🔍 DEBUG - No structured results, will use traditional search method")
                # Don't return error immediately, try traditional search method

            # Use traditional method as backup and for content scraping
            search = GoogleSearchAPIWrapper(
                google_api_key=settings.GOOGLE_API_KEY,
                google_cse_id=settings.GOOGLE_CSE_ID,
            )
            search_results = search.run(enhanced_query)

            print("Search result google", search_results)
            print("Enhanced query", enhanced_query)

            # Web scraping function to get content from URLs
            def scrape_web_page(url: str) -> str:
                print(f"🔍 DEBUG - Scraping URL: {url}")
                try:
                    # Skip PDF files and other binary content
                    if url.lower().endswith(('.pdf', '.doc', '.docx', '.zip', '.rar')):
                        print(f"🔍 DEBUG - Skipping binary file: {url}")
                        return f"Error reading URL {url}: Binary file type not supported"

                    headers = {
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
                    response = requests.get(url, headers=headers, timeout=15)
                    response.raise_for_status()

                    # Check content type
                    content_type = response.headers.get(
                        'content-type', '').lower()
                    if 'application/pdf' in content_type or 'application/octet-stream' in content_type:
                        print(
                            f"🔍 DEBUG - Skipping binary content type: {content_type}")
                        return f"Error reading URL {url}: Binary content type"

                    soup = BeautifulSoup(response.content, 'html.parser')
                    for script_or_style in soup(["script", "style", "nav", "footer", "header"]):
                        script_or_style.decompose()

                    # Check if body exists
                    if soup.body is None:
                        print(f"🔍 DEBUG - No body element found in {url}")
                        return f"Error reading URL {url}: No body content found"

                    text = soup.body.get_text(separator='\n', strip=True)
                    return text[:4000] if text else f"Error reading URL {url}: No text content found"
                except Exception as e:
                    print(f"🔍 DEBUG - Error scraping URL {url}: {e}")
                    return f"Error reading URL {url}: {e}"

            # Extract URLs if we didn't get structured results
            if not general_urls:
                for result in search_results.split("\n"):
                    if result.startswith("http"):
                        general_urls.append(result.strip())

            # Limit to top 3 URLs to prevent excessive scraping
            general_urls = general_urls[:3]
            print(f"🔍 DEBUG - Found URLs to scrape: {general_urls}")

            # Scrape content from each URL
            scraped_contents = []
            successful_scrapes = 0
            for url in general_urls:
                content = scrape_web_page(url)
                if content and not content.startswith("Error"):
                    scraped_contents.append({
                        "url": url,
                        # Limit content for LLM processing
                        "content": content[:2000]
                    })
                    successful_scrapes += 1

            print(
                f"🔍 DEBUG - Successfully scraped {successful_scrapes}/{len(general_urls)} URLs")

            # If no scraped content and no book links, still return search results text
            if not scraped_contents and not book_links and not search_results.strip():
                print(f"🔍 DEBUG - No useful content found from Google search")
                return {
                    "success": True,
                    "google_search_results": f"Tìm kiếm Google cho '{search_query}' không trả về kết quả hữu ích.",
                    "scraped_content": [],
                    "book_links": [],
                    "source": "google_search_empty"
                }

            # Return enhanced results including book links
            print(
                f"🔍 DEBUG - First scraped content: {scraped_contents[0] if scraped_contents else 'None'}")
            return {
                "success": True,
                "google_search_results": search_results,
                "scraped_content": scraped_contents,
                "book_links": book_links[:5],  # Limit to top 5 book links
                "source": "google_search"
            }

        except requests.Timeout:
            logger.error("Google Search or website scraping timeout")
            print(f"🔍 DEBUG - Google search timeout")
            return {"success": False, "error": "Search or scraping timeout"}
        except Exception as e:
            logger.error(f"Google Search error: {e}")
            print(f"🔍 DEBUG - Google search error: {e}")
            return {"success": False, "error": str(e)}

    # Enhance search query for Google

    def _enhance_search_query_for_google(self, original_query: str) -> str:
        """Enhance query specifically for Google book search."""
        enhancements = {
            "fantasy": "fantasy books novels fiction",
            "romance": "romance books love story novels",
            "mystery": "mystery thriller detective books novels",
            "sci-fi": "science fiction books novels",
            "tiểu thuyết": "novels fiction books",
            "truyện ngắn": "short stories books",
            "thơ": "poetry poems books",
            "xuân quỳnh": "Xuân Quỳnh Vietnamese poetry books poems collection",
            "vietnamese poetry": "Vietnamese poetry books poems literature",
            "poetry": "poetry books poems anthology collection"
        }

        query_lower = original_query.lower()

        # Check for specific Vietnamese authors or poets
        vietnamese_authors = ["xuân quỳnh",
                              "hồ chí minh", "tố hữu", "chế lan viên"]
        for author in vietnamese_authors:
            if author in query_lower:
                return f"{author} Vietnamese poetry books poems collection literature"

        # Check for general enhancements
        for key, enhanced in enhancements.items():
            if key in query_lower:
                return f"{enhanced} {original_query}"

        return f"books novels {original_query}"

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