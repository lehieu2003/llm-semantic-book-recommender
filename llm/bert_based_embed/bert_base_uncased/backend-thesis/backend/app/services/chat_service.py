import json
import os
import psycopg
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging
from litellm import completion, _turn_on_debug
import os
from app.core.config import settings
from app.services.advanced_search_service import get_advanced_search_service
from app.services.embedding_service import get_embedding_service
logger = logging.getLogger(__name__)
# _turn_on_debug()

class ChatService:
    """
    Service for chat-related operations.
    """
    
    def get_db_conn(self):
        """Get database connection."""
        try:
            return psycopg.connect(
                host=settings.DB_HOST,
                dbname=settings.DB_NAME,
                user=settings.DB_USER,
                password=settings.DB_PASS,
                port=settings.DB_PORT
            )
        except Exception as e:
            print(f"❌ Error connecting to DB: {e}")
            return None
    
    async def create_chat_history_tables(self):
        """
        Chat tables are already created in the database using db/create_history_chat.py.
        This method is kept for compatibility but does not create tables anymore.
        """
        # Tables are already created externally
        print("ℹ️ Chat history tables already exist in the database.")
        return {"success": True}
    
    async def create_chat_session(self, user_id: str, title: str):
        """Create a new chat session."""
        conn = self.get_db_conn()
        if not conn:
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
                
                return {
                    "success": True,
                    "session": {
                        "session_id": session[0],
                        "title": session[1],
                        "created_at": session[2]
                    }
                }
                
        except Exception as e:
            print(f"❌ Error creating chat session: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
    
    async def get_all_chat_sessions(self, user_id: str):
        """Get all chat sessions for a user."""
        conn = self.get_db_conn()
        if not conn:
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
                
                return {
                    "success": True,
                    "sessions": sessions
                }
                
        except Exception as e:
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
                    messages.append({
                        "message_id": message[0],
                        "role": message[1],
                        "content": message[2],
                        "metadata": message[3],
                        "created_at": message[4]
                    })
                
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
        """Save a chat message."""
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                # Save message
                # Convert role to message_type (user/bot)
                message_type = role
                
                cur.execute(
                    """
                    INSERT INTO chat_messages_bert_base (session_id, message_type, message_content, intent_data)
                    VALUES (%s, %s, %s, %s)
                    RETURNING message_id, created_at
                    """,
                    (session_id, message_type, content, metadata)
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

    async def get_bot_response(self,  session_id: str):
        #  get session by session_id sort by created_at desc
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT message_type AS role, message_content AS content, created_at
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
                    (session_id,)
                )
                messages = cur.fetchall()
                if not messages:
                    return {"success": False, "error": "Message not found"}
                
               
                # map to payloadMessages array
                payloadMessages = []
                for message in messages:
                    payloadMessages.append({"role": message[0], "content": message[1]})
                print(payloadMessages)
                response = completion(
                    model="gemini/gemini-2.0-flash", 
                    messages=payloadMessages)
                    # ModelResponse(id='IXHTaPSSHOfRz7IPp6Lx-Qw', created=1758687521, model='gemini-2.0-flash', object='chat.completion', system_fingerprint=None, choices=[Choices(finish_reason='stop', index=0, message=Message(content='Chào bạn! Rất vui được trò chuyện với bạn. Bạn có khỏe không? Bạn muốn mình giúp gì hôm nay?\n', role='assistant', tool_calls=None, function_call=None, images=[], thinking_blocks=[], provider_specific_fields=None))], usage=Usage(completion_tokens=27, prompt_tokens=3, total_tokens=30, completion_tokens_details=None, prompt_tokens_details=PromptTokensDetailsWrapper(audio_tokens=None, cached_tokens=None, text_tokens=3, image_tokens=None)), vertex_ai_grounding_metadata=[], vertex_ai_url_context_metadata=[], vertex_ai_safety_results=[], vertex_ai_citation_metadata=[])
                res_message = {
                    "role": "assistant",
                    "content": response.choices[0].message.content,
                    "created_at": datetime.now()
                }
                print(res_message)
                await self.save_chat_message(
                    session_id=session_id,
                    role="assistant",
                    content=response.choices[0].message.content
                )
                # todo: insert response to database
                return res_message

        except Exception as e:
            print(f"❌ Error getting bot response: {e}")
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

    # RAG (Retrieval-Augmented Generation) Functions
    async def process_chat_message_with_rag(
        self, 
        session_id: str, 
        user_id: str, 
        user_message: str,
        use_rag: bool = True
    ) -> Dict[str, Any]:
        """
        Process a chat message with RAG (Retrieval-Augmented Generation).
        
        Args:
            session_id: Chat session ID
            user_id: User ID
            user_message: User's message
            use_rag: Whether to use RAG for response generation
            
        Returns:
            Dict with user message, bot response, and context used
        """
        try:
            # Save user message
            user_msg_result = await self.save_chat_message(
                session_id=session_id,
                role="user",
                content=user_message
            )
            
            if not user_msg_result.get("success"):
                return {"success": False, "error": "Failed to save user message"}
            
            # Generate bot response
            bot_response_data = await self._generate_bot_response_v2(session_id)
            
            if not bot_response_data.get("success"):
                return {"success": False, "error": "Failed to generate bot response"}
            
            # Save bot response
            bot_msg_result = await self.save_chat_message(
                session_id=session_id,
                role="assistant",
                content=bot_response_data["response"],
                # metadata={
                #     "context_books": bot_response_data.get("context_books", []),
                #     "search_query": bot_response_data.get("search_query"),
                #     "rag_used": use_rag
                # }
            )
            
            if not bot_msg_result.get("success"):
                return {"success": False, "error": "Failed to save bot response"}
            
            return {
                "success": True,
                "user_message": user_msg_result["message"],
                "bot_message": bot_msg_result["message"],
                "context": {
                    "books_used": bot_response_data.get("context_books", []),
                    "search_query": bot_response_data.get("search_query"),
                    "rag_enabled": use_rag
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Error processing chat message with RAG: {e}")
            return {"success": False, "error": str(e)}
    
    async def _generate_bot_response(
        self, 
        user_message: str, 
        session_id: str,
        use_rag: bool = True
    ) -> Dict[str, Any]:
        """
        Generate bot response using RAG if enabled.
        
        Args:
            user_message: User's message
            session_id: Chat session ID for context
            use_rag: Whether to use RAG
            
        Returns:
            Dict with response and context information
        """
        try:
            context_books = []
            search_query = None
            
            if use_rag:
                # Extract search intent from user message
                search_query = user_message
                print(search_query)
                if search_query:
                    # Get relevant books using advanced search
                    search_service = get_advanced_search_service()
                    search_results = await search_service.hybrid_search(
                        query=search_query,
                        limit=5,
                        semantic_weight=0.7,
                        keyword_weight=0.3
                    )
                    
                    context_books = search_results[:3]  # Use top 3 most relevant books
            
            # Get recent conversation context
            recent_context = await self._get_recent_conversation_context(session_id)
            # Generate response based on context
            response = await self._generate_contextual_response(
                user_message=user_message,
                context_books=context_books,
                conversation_context=recent_context
            )
            
            
            return {
                "success": True,
                "response": response,
                "context_books": context_books,
                "search_query": search_query
            }
            
        except Exception as e:
            logger.error(f"❌ Error generating bot response: {e}")
            return {
                "success": False,
                "error": str(e),
                "response": "Xin lỗi, tôi gặp sự cố khi xử lý tin nhắn của bạn. Vui lòng thử lại sau."
            }
    async def _generate_bot_response_v2(self, session_id: str) -> Dict[str, Any]:
        # get session history by session_id sort by created_at asc
        conn = self.get_db_conn()
        if not conn:
            return {"success": False, "error": "Database connection failed"}
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT message_type AS role, message_content AS content, created_at
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
                    (session_id,)
                )
                messages = cur.fetchall()
                if not messages:
                    return {"success": False, "error": "Message not found"}
             
                tools = [
                    {
                        "type": "function",
                        "function": {
                            "name": "semantic_search_books",
                            "description": "Search books using semantic search",
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "query": {"type": "string", "description": "The search query. If user asks for books similar to a title, convert it to descriptive tags/genres instead of copying their sentence."},
                                    "top_k": {"type": "integer", "description": "The number of results to return"},
                                    "search_type": {"type": "string", "description": "The search type: semantic or exact"}
                                },
                                "required": ["query", "top_k", "search_type"]
                            }
                        }
                    }
                ]
                system_prompt = system_prompt = """
You are a helpful assistant specialized in recommending books. 

Rules:
- If the user asks for book recommendations, similar books, or related books, you MUST call the tool `semantic_search_books`.
- When generating the `query` parameter for the tool, you MUST:
  * Not copy the user’s question literally.
  * Extract the main genres, themes, styles, or keywords from the user’s request.
  * Convert them into short English tags separated by commas.
  * Example: 
      User: "Sách giống Harry Potter"
      Query: "fantasy, magic, wizard school, adventure"
- After calling the tool, you MUST always answer the user’s request based on the tool results (even if not perfect).
- The final answer format must be:

"Dựa trên yêu cầu của bạn, tôi có thể đề xuất những cuốn sách sau:\n\n"
+ (list each book with: ISBN, Title, Author, Short Description, Similarity Score)
+ Present the list in a clean, readable format (keep the same language as the books data)
""" 
                payloadMessages = [
                    {"role": "system", "content": system_prompt},
                ]
                for message in messages:
                    payloadMessages.append({"role": message[0], "content": message[1]})
                response = completion(
                    model="gemini/gemini-2.0-flash",
                    messages=payloadMessages,
                    tools=tools,
                    tool_choice="auto"

                )
                if(response.choices[0].message.tool_calls):
                    raw_params = response.choices[0].message.tool_calls[0].function.arguments
                    params_dict = json.loads(raw_params)
                    search_query = params_dict["query"]
                    top_k = params_dict["top_k"]
                    search_type = params_dict["search_type"]
                    search_service = get_advanced_search_service()
                    search_results = await search_service.semantic_search_v3(
                        query=search_query,
                        limit=top_k,
                        threshold=0.5
                    )
                    # append tool call from before response
                    payloadMessages.append({
                        "role": "assistant",
                        "tool_calls": response.choices[0].message.tool_calls
                    })
                    payloadMessages.append({"role": "tool", "tool_call_id": response.choices[0].message.tool_calls[0].id, "content": json.dumps(search_results)})
                    print(payloadMessages)
                    response = completion(
                        model="gemini/gemini-2.0-flash",
                        messages=payloadMessages,
                        tools=tools,
                        tool_choice="auto"
                    )
                    return {
                        "success": True,
                        "response": response.choices[0].message.content,
                        "context_books": search_results,
                        "search_query": search_query
                    }
                return {
                    "success": True,
                    "response": response.choices[0].message.content,
                    "context_books": [],
                    "search_query": None
                }
        except Exception as e:
            logger.error(f"❌ Error getting session history: {e}")
            return {"success": False, "error": str(e)}
        finally:
            conn.close()
        
    async def _extract_book_search_intent(self, message: str) -> Optional[str]:
        """
        Extract book search intent from user message.
        
        Args:
            message: User's message
            
        Returns:
            Search query if book-related intent detected, None otherwise
        """
        # Simple keyword-based intent detection
        # In a real implementation, you might use NLP models
        
        book_keywords = [
            "book", "sách", "novel", "tiểu thuyết", "author", "tác giả",
            "recommend", "đề xuất", "suggest", "gợi ý", "read", "đọc",
            "fiction", "non-fiction", "genre", "thể loại", "story", "câu chuyện"
        ]
        
        message_lower = message.lower()
        
        # Check if message contains book-related keywords
        has_book_intent = any(keyword in message_lower for keyword in book_keywords)
        
        if has_book_intent:
            # Return the original message as search query
            # You could enhance this with more sophisticated query extraction
            return message
        
        return None
    
    async def _get_recent_conversation_context(self, session_id: str) -> List[Dict[str, Any]]:
        """
        Get recent conversation context for better response generation.
        
        Args:
            session_id: Chat session ID
            
        Returns:
            List of recent messages
        """
        conn = self.get_db_conn()
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT message_type AS role, message_content AS content, created_at
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (session_id, settings.CHAT_CONTEXT_WINDOW)
                )
                
                messages = []
                for row in cur.fetchall():
                    messages.append({
                        "role": row[0],
                        "content": row[1],
                        "timestamp": row[2]
                    })
                
                # Reverse to get chronological order
                return list(reversed(messages))
                
        except Exception as e:
            logger.error(f"❌ Error getting conversation context: {e}")
            return []
        finally:
            conn.close()
    
    async def _generate_contextual_response(
        self,
        user_message: str,
        context_books: List[Dict[str, Any]],
        conversation_context: List[Dict[str, Any]]
    ) -> str:
        """
        Generate a contextual response based on books and conversation history.
        
        Args:
            user_message: User's current message
            context_books: Relevant books found via search
            conversation_context: Recent conversation history
            
        Returns:
            Generated response string
        """
        # This is a simplified response generation
        # In a real implementation, you would integrate with an LLM like GPT, Claude, etc.
        
        if context_books:
            # Generate response with book recommendations
            book_titles = [book.get('title', '') for book in context_books[:3]]
            response = f"Dựa trên yêu cầu của bạn, tôi có thể đề xuất những cuốn sách sau:\n\n"
            
            for i, book in enumerate(context_books[:3], 1):
                title = book.get('title', 'Không rõ tiêu đề')
                authors = book.get('authors', 'Không rõ tác giả')
                rating = book.get('average_rating', 0)
                description = book.get('description', '')[:150] + "..." if book.get('description') else "Không có mô tả"
                
                response += f"{i}. **{title}** - {authors}\n"
                if rating > 0:
                    response += f"   ⭐ Đánh giá: {rating:.1f}/5\n"
                response += f"   📖 {description}\n\n"
            
            response += "Bạn có muốn tôi cung cấp thêm thông tin về cuốn sách nào không?"
            
        else:
            # Generate general response
            if any(keyword in user_message.lower() for keyword in ["xin chào", "hello", "hi", "chào"]):
                response = "Xin chào! Tôi là trợ lý AI chuyên về sách. Tôi có thể giúp bạn tìm kiếm, đề xuất sách phù hợp với sở thích của bạn. Bạn đang tìm loại sách gì?"
            elif any(keyword in user_message.lower() for keyword in ["cảm ơn", "thank", "thanks"]):
                response = "Rất vui được giúp bạn! Nếu bạn cần thêm đề xuất sách hoặc có câu hỏi gì khác, đừng ngần ngại hỏi tôi nhé!"
            else:
                response = "Tôi hiểu bạn đang quan tâm đến sách. Tôi có thể giúp bạn tìm kiếm sách theo thể loại, tác giả, hoặc chủ đề mà bạn yêu thích. Bạn có thể chia sẻ thêm về loại sách bạn muốn đọc không?"
        
        return response

# Dependency to inject the ChatService
def get_chat_service():
    """
    Dependency for injecting the ChatService.
    """
    return ChatService()
