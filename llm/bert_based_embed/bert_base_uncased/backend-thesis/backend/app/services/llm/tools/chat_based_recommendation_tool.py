"""
Chat-based recommendation tool for LangGraph agent
"""

import asyncio
from langchain.tools import tool
from app.services.chat_based_recommendation_service import get_chat_based_recommendation_service


@tool
def chat_based_recommendations(user_id: str, conversation_id: str = None, days_back: int = 30, limit: int = 10):
    """
    Get personalized book recommendations based on user's chat conversations and book sharing history.
    Analyzes conversation patterns, book sharing context, and uses AI to understand reading preferences.
    
    Args:
        user_id: User ID to get recommendations for
        conversation_id: Optional specific conversation ID to analyze
        days_back: Number of days back to analyze chat history (default 30)
        limit: Number of recommendations to return (default 10)
    
    Returns:
        List of recommended books based on chat analysis with metadata about the recommendation reasoning
    """
    try:
        print(f"\n💬 Getting chat-based recommendations for user {user_id}")
        print(f"   - Conversation ID: {conversation_id if conversation_id else 'All conversations'}")
        print(f"   - Days back: {days_back}")
        print(f"   - Limit: {limit}")
        
        chat_rec_service = get_chat_based_recommendation_service()
        
        # Run the async function
        result = asyncio.run(chat_rec_service.get_chat_based_recommendations(
            user_id=user_id,
            conversation_id=conversation_id,
            days_back=days_back,
            limit=limit
        ))
        
        if result.get("success"):
            books = result.get("recommendations", [])
            metadata = result.get("metadata", {})
            
            print(f"   ✅ Found {len(books)} chat-based recommendations")
            print(f"   📊 Analyzed {metadata.get('analyzed_shares', 0)} book shares")
            
            return {
                "books": books,
                "method": "chat_based_rag",
                "total_found": len(books),
                "analysis_summary": metadata.get('conversation_summary', ''),
                "analyzed_shares": metadata.get('analyzed_shares', 0),
                "reasoning": "Based on your book sharing patterns and conversation topics"
            }
        else:
            error_msg = result.get("error", "Failed to generate chat-based recommendations")
            print(f"   ❌ Chat-based recommendation failed: {error_msg}")
            return {"error": error_msg}
            
    except Exception as e:
        print(f"❌ Error in chat_based_recommendations: {e}")
        return {"error": f"Chat-based recommendation tool failed: {str(e)}"}