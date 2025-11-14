"""
Chat-Based Book Recommendation Service

This service analyzes user's book sharing patterns in conversations to provide 
personalized book recommendations using conversation summarization and RAG.
"""

import asyncio
import json
import logging
from typing import Dict, List, Any, Optional, Tuple
from uuid import UUID
from datetime import datetime, timedelta

import psycopg
from groq import Groq

from app.core.config import settings
from app.services.embedding_service import get_embedding_service
from app.services.advanced_search_service import get_advanced_search_service

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Groq client for conversation summarization
if not settings.GROQ_API_KEY:
    logger.error("GROQ_API_KEY is not set in environment variables.")
    groq_client = None
else:
    groq_client = Groq(api_key=settings.GROQ_API_KEY)

MODEL_NAME = "llama-3.3-70b-versatile"


class ChatBasedRecommendationService:
    """Service for chat-based book recommendations using conversation analysis"""
    
    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.search_service = get_advanced_search_service()
    
    def get_db_conn(self):
        """Get database connection"""
        try:
            logger.info("🔗 Attempting database connection for chat-based recommendations...")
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
            return None

    async def get_chat_based_recommendations(
        self, 
        user_id: str, 
        conversation_id: Optional[str] = None,
        days_back: int = 30,
        limit: int = 10
    ) -> Dict[str, Any]:
        """
        Main method to get personalized book recommendations based on chat conversations
        
        Args:
            user_id: UUID of the user
            conversation_id: Optional specific conversation ID to analyze
            days_back: Number of days back to analyze (default 30)
            limit: Number of recommendations to return
            
        Returns:
            Dict containing recommendations and metadata
        """
        try:
            logger.info(f"🔍 Getting conversation-based recommendations for conversation: {conversation_id}")
            
            # 1. Extract book shares + messages from THIS conversation only
            conversation_data = await self._get_conversation_book_shares_and_messages(conversation_id, days_back)
            
            # 2. Get additional conversation context (recent messages)
            context_messages = await self._get_additional_conversation_context(conversation_id, 20)
            
            if not conversation_data:
                logger.info("No book shares found in this conversation")
                return {
                    "success": True,
                    "recommendations": [],
                    "metadata": {
                        "reason": "No book sharing history found in this conversation",
                        "analyzed_shares": 0,
                        "conversation_id": conversation_id
                    }
                }
            
            # 3. Summarize conversation patterns using Groq LLM
            conversation_summary = await self._summarize_conversation_context(
                conversation_data, 
                context_messages
            )
            
            if not conversation_summary:
                logger.warning("Failed to generate conversation summary")
                return {
                    "success": False,
                    "error": "Failed to analyze conversation patterns"
                }
            
            # 4. Convert summary to embeddings and retrieve similar books
            recommendations = await self._retrieve_similar_books(
                conversation_summary, 
                limit,
                exclude_books=[share['book_id'] for share in conversation_data]
            )
            
            logger.info(f"✅ Generated {len(recommendations)} conversation-based recommendations")
            
            return {
                "success": True,
                "recommendations": recommendations,
                "metadata": {
                    "conversation_summary": conversation_summary[:200] + "..." if len(conversation_summary) > 200 else conversation_summary,
                    "analyzed_shares": len(conversation_data),
                    "conversation_id": conversation_id,
                    "context_messages": len(context_messages),
                    "method": "conversation_based_rag"
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Error in get_chat_based_recommendations: {e}")
            return {
                "success": False,
                "error": f"Failed to generate recommendations: {str(e)}"
            }

    async def _get_conversation_book_shares_and_messages(
        self, 
        conversation_id: str, 
        days_back: int = 365
    ) -> List[Dict[str, Any]]:
        """Extract book shares AND related messages from a specific conversation"""
        
        conn = self.get_db_conn()
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                # Query chỉ lấy book_shares + messages thuộc conversation_id cụ thể
                query = """
                    SELECT 
                        bs.book_id,
                        bs.comment,
                        bs.created_at,
                        bs.shared_by_user_id,
                        cm.content as message_content,
                        cm.conversation_id,
                        cm.sender_id,
                        b.title,
                        b.authors,
                        b.description,
                        b.categories,
                        b.simple_categories,
                        cc.name as conversation_name,
                        cc.is_group
                    FROM book_shares bs
                    JOIN chat_messages cm ON bs.message_id = cm.id
                    JOIN books b ON bs.book_id = b.isbn13
                    JOIN chat_conversations cc ON cm.conversation_id = cc.id
                    WHERE cm.conversation_id = %s
                    AND bs.created_at >= NOW() - INTERVAL '%s days'
                    AND cm.is_deleted = FALSE
                    ORDER BY bs.created_at DESC LIMIT 50
                """
                
                params = (conversation_id, days_back)
                cur.execute(query, params)
                results = cur.fetchall()
                
                # Convert to list of dictionaries
                conversation_data = []
                for row in results:
                    conversation_data.append({
                        'book_id': row[0],
                        'comment': row[1],
                        'created_at': row[2],
                        'shared_by_user_id': row[3],
                        'message_content': row[4],
                        'conversation_id': row[5],
                        'sender_id': row[6],
                        'title': row[7],
                        'authors': row[8],
                        'description': row[9],
                        'categories': row[10],
                        'simple_categories': row[11],
                        'conversation_name': row[12],
                        'is_group': row[13]
                    })
                
                logger.info(f"📚 Found {len(conversation_data)} book shares + messages in conversation")
                return conversation_data
                
        except Exception as e:
            logger.error(f"❌ Error fetching conversation data: {e}")
            return []
        finally:
            conn.close()

    async def _get_additional_conversation_context(
        self, 
        conversation_id: str, 
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Get recent messages from conversation for additional context"""
        
        conn = self.get_db_conn()
        if not conn:
            return []
        
        try:
            with conn.cursor() as cur:
                # Lấy những messages gần đây nhất trong conversation để có context
                query = """
                    SELECT 
                        cm.content,
                        cm.created_at,
                        cm.sender_id
                    FROM chat_messages cm
                    WHERE cm.conversation_id = %s
                    AND cm.is_deleted = FALSE
                    AND LENGTH(TRIM(cm.content)) > 10  -- Bỏ qua messages quá ngắn
                    ORDER BY cm.created_at DESC LIMIT %s
                """
                
                cur.execute(query, (conversation_id, limit))
                results = cur.fetchall()
                
                context_messages = []
                for row in results:
                    context_messages.append({
                        'content': row[0],
                        'created_at': row[1],
                        'sender_id': row[2]
                    })
                
                logger.info(f"💬 Found {len(context_messages)} context messages")
                return context_messages
                
        except Exception as e:
            logger.error(f"❌ Error fetching conversation context: {e}")
            return []
        finally:
            conn.close()

    async def _summarize_conversation_context(
        self, 
        conversation_data: List[Dict], 
        context_messages: List[Dict]
    ) -> Optional[str]:
        """Use Groq Llama to summarize conversation's book sharing patterns + general context"""
        
        if not groq_client:
            logger.error("Groq client not initialized")
            return None
        
        try:
            # Build comprehensive context from book shares + conversation messages
            book_context = self._build_book_sharing_context(conversation_data)
            message_context = self._build_message_context(context_messages)
            
            prompt = f"""
Analyze this specific conversation's book sharing patterns and general discussion context:

BOOK SHARING ACTIVITY:
{book_context}

RECENT CONVERSATION CONTEXT:
{message_context}

Based on this conversation's context, please provide a focused analysis:

1. **What themes and topics** are being discussed in this conversation?
2. **What types of books** are being shared and why?
3. **What reading preferences** can you identify from this specific conversation?
4. **What mood or interests** does this conversation reflect?

Please write a concise summary (2-3 paragraphs) that captures the conversation's literary interests and context for finding similar books.

Summary:
"""

            # Call Groq API
            response = groq_client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=500
            )
            
            summary = response.choices[0].message.content.strip()
            logger.info(f"📝 Generated conversation summary: {len(summary)} characters")
            
            # Print full summary for debugging
            print("\n" + "="*80)
            print("🤖 FULL CONVERSATION SUMMARY:")
            print("="*80)
            print(summary)
            print("="*80 + "\n")
            
            return summary
            
        except Exception as e:
            logger.error(f"❌ Error generating conversation summary: {e}")
            return None

    def _build_book_sharing_context(self, conversation_data: List[Dict]) -> str:
        """Build formatted context from conversation's book shares"""
        
        if not conversation_data:
            return "No book sharing activity found in this conversation."
        
        context_parts = []
        
        for i, share in enumerate(conversation_data, 1):
            context_part = f"""
Book Share {i}:
- Title: {share['title']}
- Author(s): {share['authors']}
- Categories: {share['simple_categories'] or share['categories']}
- User's comment when sharing: {share['comment'] or 'No comment'}
- Message context: {share['message_content'][:150]}...
- Date shared: {share['created_at'].strftime('%Y-%m-%d %H:%M')}
"""
            context_parts.append(context_part)
        
        return "\n".join(context_parts)

    def _build_message_context(self, context_messages: List[Dict]) -> str:
        """Build formatted context from recent conversation messages"""
        
        if not context_messages:
            return "No recent conversation context available."
        
        context_parts = []
        
        for i, msg in enumerate(context_messages[-10:], 1):  # Latest 10 messages
            # Truncate very long messages
            content = msg['content'][:100] + "..." if len(msg['content']) > 100 else msg['content']
            context_parts.append(f"Message {i}: {content}")
        
        return "\n".join(context_parts)

    def _extract_key_terms_from_summary(self, summary: str) -> List[str]:
        """Extract key terms and topics from conversation summary for debugging"""
        import re
        
        # Simple keyword extraction for debugging
        text = summary.lower()
        
        # Remove common words and extract meaningful terms
        stop_words = {
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 
            'are', 'is', 'was', 'were', 'be', 'been', 'have', 'has', 'had', 'do', 'does', 
            'did', 'will', 'would', 'should', 'could', 'may', 'might', 'can', 'this', 
            'that', 'these', 'those', 'a', 'an', 'as', 'from', 'into', 'through'
        }
        
        # Extract words (letters only, 3+ chars)
        words = re.findall(r'\b[a-z]{3,}\b', text)
        
        # Filter out stop words and get unique terms
        key_terms = []
        for word in words:
            if word not in stop_words and word not in key_terms:
                key_terms.append(word)
        
        # Return all key terms for debugging
        return key_terms

    async def _retrieve_similar_books(
        self, 
        conversation_summary: str, 
        limit: int,
        exclude_books: List[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve similar books using conversation summary and existing RAG pipeline"""
        
        try:
            # Generate embedding for the conversation summary
            logger.info("🔄 Generating embedding for conversation summary...")
            
            # Print detailed info about summary processing
            print("\n" + "="*60)
            print("🔤 CONVERSATION SUMMARY → EMBEDDING PROCESSING:")
            print("="*60)
            print(f"📝 Original Summary Length: {len(conversation_summary)} characters")
            print(f"📄 Summary Content Preview:")
            print(f"'{conversation_summary[:300]}...'")
            print("-" * 60)
            
            # Extract key terms for debugging
            key_terms = self._extract_key_terms_from_summary(conversation_summary)
            print(f"🔑 Extracted Key Terms: {key_terms}")
            print("-" * 60)
            
            # Generate embedding
            print("🤖 Calling embedding service...")
            summary_embedding = await self.embedding_service.get_embedding(conversation_summary)
            
            if summary_embedding:
                print(f"✅ Embedding Generated Successfully!")
                print(f"📊 Embedding Vector Info:")
                print(f"   - Dimension: {len(summary_embedding)}")
                print(f"   - Sample values: {summary_embedding[:5]}")
                print(f"   - Vector norm: {sum(x**2 for x in summary_embedding)**0.5:.4f}")
            else:
                print("❌ Failed to generate embedding")
                print("="*60 + "\n")
                logger.error("Failed to generate embedding for conversation summary")
                return []
            
            print("="*60 + "\n")
            
            if not summary_embedding:
                logger.error("Failed to generate embedding for conversation summary")
                return []
            
            # Use existing semantic search with the summary embedding
            logger.info("🔍 Searching for similar books using semantic search...")
            
            # First try direct embedding search if available
            try:
                print(f"🎯 Searching with threshold 0.3 for better results...")
                search_results = await self.search_service.semantic_search_by_embedding(
                    embedding=summary_embedding,
                    limit=limit * 3,  # Get more results for filtering
                    threshold=0.3  # Lower threshold for better recall
                )
                print(f"🔍 Found {len(search_results)} initial search results")
            except AttributeError:
                # Fallback to text-based semantic search
                logger.info("Using fallback text-based semantic search...")
                search_results = await self.search_service.semantic_search_v2(
                    query=conversation_summary,
                    limit=limit * 3,
                    threshold=0.3
                )
            
            # Filter out books the user has already shared
            exclude_books = exclude_books or []
            print(f"📋 Books to exclude: {exclude_books}")
            
            filtered_results = [
                book for book in search_results 
                if book.get('isbn13') not in exclude_books
            ]
            print(f"✅ After filtering: {len(filtered_results)} books remaining")
            
            # Return top results
            recommendations = filtered_results[:limit]
            
            # Debug: Print similarity scores
            for i, rec in enumerate(recommendations, 1):
                print(f"📖 Recommendation {i}: {rec.get('title', 'N/A')} (Score: {rec.get('similarity_score', 0):.3f})")
            
            # Enhance with recommendation reasoning
            for rec in recommendations:
                rec['recommendation_reason'] = 'Based on your book sharing patterns and conversation topics'
                rec['recommendation_method'] = 'chat_based_rag'
                rec['confidence_score'] = rec.get('similarity_score', 0.0)
            
            logger.info(f"📖 Retrieved {len(recommendations)} book recommendations")
            return recommendations
            
        except Exception as e:
            logger.error(f"❌ Error retrieving similar books: {e}")
            return []

    async def get_conversation_based_recommendations(
        self, 
        conversation_id: str, 
        current_user_id: str, 
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Get recommendations based on a specific conversation's book shares and context
        (for use in chat interface)
        """
        return await self.get_chat_based_recommendations(
            user_id=current_user_id,
            conversation_id=conversation_id,
            days_back=365,  # Analyze full conversation history
            limit=limit
        )


# Dependency injection
def get_chat_based_recommendation_service() -> ChatBasedRecommendationService:
    """Dependency for injecting ChatBasedRecommendationService"""
    return ChatBasedRecommendationService()