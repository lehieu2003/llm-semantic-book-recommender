from flask import Blueprint, jsonify, request, render_template
import traceback

# Assuming db_utils.py and auth_utils.py are in the parent utils directory
from utils.db_utils import get_db_conn
from utils.auth_utils import require_auth, get_current_user # Assuming get_current_user is in auth_utils

# Assuming your db functions are accessible via sys.path.append in app.py
from create_history_chat import (
    get_chat_history, get_all_chat_sessions, create_chat_session,
    clear_chat_history, delete_chat_session, update_session_title, save_chat_message
)

# Assuming search_service.py is in the parent services directory
from services.search_service import analyze_user_intent, exact_book_search, thematic_search, generate_response

chat_api_bp = Blueprint('chat_api', __name__, url_prefix='/api/chat')

@chat_api_bp.route('', methods=['POST'])
@require_auth
def handle_chat_message(current_user):
    """Handle chat messages with user authentication."""
    try:
        data = request.get_json()
        user_input = data.get('message')
        session_id = data.get('session_id')

        if not user_input or not session_id:
            return jsonify({'error': 'Message and session_id are required'}), 400

        # Save user message
        save_chat_message(session_id, 'user', user_input)

        # Analyze intent
        intent = analyze_user_intent(user_input)
        search_results = []
        response_data = {'books': [], 'message': ''}

        if intent.get('search_type') == "exact":
            search_results = exact_book_search(intent['keywords'][0], top_k=intent.get('numberOfBooks', 3))
            # Format for exact search results if different from thematic
            response_data['books'] = [
                {
                    'isbn13': row[0],
                    'title': row[1],
                    'authors': row[2],
                    'page_content': row[3],
                    'similarity': row[4],
                    'description': row[5],
                    'thumbnail': row[6]
                } for row in search_results
            ]
        elif intent.get('search_type') == "thematic":
            search_results = thematic_search(intent['keywords'], top_k=intent.get('numberOfBooks', 3))
            # Format for thematic search results
            response_data['books'] = [
                {
                    'title': row[0],
                    'authors': row[1],
                    'page_content': row[2], # Assuming this is the excerpt
                    'similarity': row[3],
                    'description': row[4],
                    'thumbnail': row[5]
                } for row in search_results
            ]

        ai_response = generate_response(user_input, search_results, intent.get('search_type'))
        response_data['message'] = ai_response
        
        # Save bot response
        save_chat_message(
            session_id, 
            'bot', 
            ai_response, 
            search_type=intent.get("search_type"),
            intent_data=intent,
            books_data=response_data['books'] # Save the formatted books data
        )
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"❌ An error occurred during chat: {e}")
        traceback.print_exc()
        error_response = "Xin lỗi, có lỗi xảy ra. Vui lòng thử lại sau."
        # session_id might not be available if error is early
        # Consider how to handle saving error if session_id is known
        return jsonify({'error': error_response, 'message': error_response}), 500

@chat_api_bp.route('/history/<session_id>')
@require_auth
def get_chat_history_route(current_user, session_id):
    """Get chat history for a session from database"""
    # Add verification if session_id belongs to current_user if necessary
    return jsonify(get_chat_history(session_id))

@chat_api_bp.route('/sessions')
@require_auth
def get_all_sessions_route(current_user):
    """Get all chat sessions for the current user from database"""
    user_id = current_user['user_id']
    sessions = get_all_chat_sessions(user_id)
    return jsonify({'sessions': sessions})

@chat_api_bp.route('/new', methods=['POST'])
@require_auth
def create_new_chat_route(current_user):
    """Create a new chat session for the current user in database"""
    user_id = current_user['user_id']
    session_id = create_chat_session(user_id=user_id)
    if session_id:
        return jsonify({'session_id': session_id})
    else:
        return jsonify({'error': 'Failed to create new session'}), 500

@chat_api_bp.route('/clear/<session_id>', methods=['POST'])
@require_auth
def clear_chat_history_route(current_user, session_id):
    """Clear chat history for a session in database"""
    try:
        user_id = current_user['user_id']
        # Optional: Verify the session belongs to the current user before clearing
        # This might involve a DB query if not already handled by `clear_chat_history`
        result = clear_chat_history(session_id, user_id) # Assuming clear_chat_history can take user_id for verification
        if result:
            return jsonify({'success': True, 'message': 'Chat history cleared'})
        else:
            return jsonify({'success': False, 'error': 'Failed to clear chat history or session not found'}), 404
    except Exception as e:
        print(f"❌ Exception in clear_chat_history_route: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'An error occurred'}), 500

@chat_api_bp.route('/delete/<session_id>', methods=['DELETE'])
@require_auth
def delete_chat_session_route(current_user, session_id):
    """Delete a chat session from database"""
    try:
        user_id = current_user['user_id']
        # Optional: Verify the session belongs to the current user before deleting
        result = delete_chat_session(session_id, user_id) # Assuming delete_chat_session can take user_id for verification
        if result:
            return jsonify({'success': True, 'message': 'Chat session deleted'})
        else:
            return jsonify({'success': False, 'error': 'Failed to delete chat session or session not found'}), 404
    except Exception as e:
        print(f"❌ Exception in delete_chat_session_route: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'An error occurred'}), 500

@chat_api_bp.route('/rename/<session_id>', methods=['POST'])
@require_auth
def rename_chat_session_route(current_user, session_id):
    """Rename a chat session in database"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        new_title = data.get('title', '').strip()
        if not new_title:
            return jsonify({'success': False, 'error': 'Title is required'}), 400
        
        user_id = current_user['user_id']
        # Optional: Verify the session belongs to the current user before renaming
        if update_session_title(session_id, new_title, user_id): # Assuming update_session_title can take user_id
            return jsonify({'success': True, 'message': 'Session renamed successfully'})
        else:
            return jsonify({'success': False, 'error': 'Failed to rename session or session not found'}), 404
    except Exception as e:
        print(f"❌ Exception in rename_chat_session: {e}")
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'An error occurred'}), 500
