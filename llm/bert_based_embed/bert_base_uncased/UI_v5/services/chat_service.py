"""
Chat service for handling chat-related operations
"""
import sys
import os
import traceback
import logging
from services.book_service import exact_book_search, thematic_search
from services.embedding_service import analyze_user_intent, generate_response

# Import chat history functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'db')))
from create_history_chat import save_chat_message

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def handle_chat_message(user_message: str, session_id: str, user_id: str = None):
    """Handle a chat message and return response with book recommendations.
    
    Args:
        user_message (str): The message sent by the user
        session_id (str): The ID of the current chat session
        user_id (str, optional): The ID of the user. Defaults to None.
    """
    try:
        # Validate inputs
        if not user_message or not session_id:
            logger.error("Missing required parameters: user_message or session_id")
            raise ValueError("Missing required parameters")
            
        # Use 'anonymous' as default user_id if not provided
        if user_id is None or user_id.strip() == '':
            logger.warning("No user_id provided, using 'anonymous'")
            user_id = 'anonymous'
        
        # Save user message to database
        save_chat_message(session_id, 'user', user_message, user_id=user_id)
        
        # Analyze user intent
        intent = analyze_user_intent(user_message)
        logger.info(f"🎯 Detected intent: {intent}")
        
        # Search for books based on intent
        search_results = []
        if intent["search_type"] == "exact":
            search_results = exact_book_search(intent["keywords"], top_k=5)
        elif intent["search_type"] == "thematic":
            search_results = thematic_search(intent["keywords"], top_k=5)
        
        logger.info(f"📚 Found {len(search_results)} books")
        logger.info(f"🔍 Search results structure: {search_results[:1] if search_results else 'Empty'}")
        
        # Generate AI response
        ai_response = generate_response(user_message, search_results, intent["search_type"])
        
        # Format search results for API response (different from what generate_response needs)
        formatted_results = []
        
        # Validate and format search results
        if search_results:
            try:
                for i, result in enumerate(search_results):
                    if not result or len(result) == 0:
                        logger.warning(f"⚠️ Empty result at index {i}: {result}")
                        continue
                    
                    if intent["search_type"] == "exact":
                        # Validate exact search result structure (expected: isbn13, title, authors, page_content, similarity, description, thumbnail)
                        if len(result) < 6:
                            logger.warning(f"⚠️ Invalid exact search result at index {i}, expected 6+ fields, got {len(result)}: {result}")
                            continue
                        
                        formatted_results.append({
                            'title': result[1] if len(result) > 1 else 'Unknown Title',
                            'author': result[2] if len(result) > 2 else 'Unknown Author',
                            'isbn': result[0] if len(result) > 0 else '',
                            'similarity_score': result[4] if len(result) > 4 else 0,
                            'description': result[5][:300] if len(result) > 5 and result[5] else 'No description available',
                            'excerpt': result[3][:200] if len(result) > 3 and result[3] else 'No excerpt available'
                        })
                    else:  # thematic search
                        # Validate thematic search result structure (expected: title, authors, page_content, similarity, description, thumbnail)
                        if len(result) < 5:
                            logger.warning(f"⚠️ Invalid thematic search result at index {i}, expected 5+ fields, got {len(result)}: {result}")
                            continue
                        
                        formatted_results.append({
                            'title': result[0] if len(result) > 0 else 'Unknown Title',
                            'author': result[1] if len(result) > 1 else 'Unknown Author',
                            'description': result[4][:300] if len(result) > 4 and result[4] else 'No description available',
                            'similarity_score': result[3] if len(result) > 3 else 0,
                            'excerpt': result[2][:200] if len(result) > 2 and result[2] else 'No excerpt available'
                        })
                
                logger.info(f"✅ Formatted {len(formatted_results)} valid results")
                
            except Exception as format_error:
                logger.error(f"❌ Error formatting search results: {format_error}")
                formatted_results = []
        
        # Prepare response data
        response_data = {
            'message': ai_response,
            'books': formatted_results,
            'search_type': intent["search_type"],
            'intent': intent
        }
        
        # Save AI response to database
        save_chat_message(
            session_id, 
            'bot', 
            ai_response, 
            search_type=intent["search_type"],
            intent_data=intent,
            books_data=formatted_results,
            user_id=user_id
        )
        
        return response_data
        
    except Exception as e:
        # Log full traceback for debugging
        error_traceback = traceback.format_exc()
        logger.error(f"❌ Error in handle_chat_message: {str(e)}\n{error_traceback}")
        
        error_response = "Xin lỗi, có lỗi xảy ra. Vui lòng thử lại sau."
        
        # Try to save error response to database
        try:
            save_chat_message(
                session_id, 
                'bot', 
                error_response, 
                search_type='error',
                user_id=user_id if user_id else 'anonymous'
            )
        except Exception as db_error:
            logger.error(f"Failed to save error message to database: {str(db_error)}")
        
        # Return an error response to the client rather than raising the exception
        return {
            'message': error_response,
            'books': [],
            'search_type': 'error',
            'error': str(e)
        }
