"""
Chat routes for the LLM Semantic Book Recommender
"""
from flask import Blueprint, request, jsonify, render_template
from api.middleware.auth_middleware import require_auth, get_current_user
from services.chat_service import handle_chat_message
import sys
import os

# Import chat history functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'db')))
from create_history_chat import (
    get_chat_history, get_all_chat_sessions, create_chat_session,
    clear_chat_history, delete_chat_session, update_session_title
)

chat_bp = Blueprint('chat', __name__)

@chat_bp.route('/chat')
@require_auth
def chat_page():
    """Serve the chat page for authenticated users."""
    return render_template('pages/chat.html')

@chat_bp.route('/api/chat', methods=['POST'])
@require_auth
def chat():
    """Handle chat messages with user authentication."""
    try:
        user = get_current_user()
        user_id = user['user_id'] if user and 'user_id' in user else 'anonymous'
        data = request.get_json()
        
        user_message = data.get('message', '').strip()
        session_id = data.get('session_id')
        
        if not user_message:
            return jsonify({'error': 'Message cannot be empty'}), 400
        
        if not session_id:
            return jsonify({'error': 'Session ID is required'}), 400
        
        # Verify that the session belongs to the current user
        session_data = get_chat_history(session_id)
        if not session_data.get('metadata'):
            return jsonify({'error': 'Session not found'}), 404
        
        # Handle case where metadata doesn't have user_id
        session_user_id = session_data.get('metadata', {}).get('user_id', 'anonymous')
        
        # Skip session user check for anonymous users or when session doesn't have user_id
        if user_id != 'anonymous' and session_user_id != 'anonymous' and session_user_id != user_id:
            return jsonify({'error': 'Session access denied'}), 403
        
        # Handle the chat message using the chat service
        response_data = handle_chat_message(user_message, session_id, user_id)
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"❌ An error occurred during chat: {e}")
        import traceback
        traceback.print_exc()
        error_response = "Xin lỗi, có lỗi xảy ra. Vui lòng thử lại sau."
        return jsonify({'error': str(e), 'message': error_response}), 500

@chat_bp.route('/api/chat/history/<session_id>')
@require_auth
def get_chat_history_route(session_id):
    """Get chat history for a session from database"""
    return jsonify(get_chat_history(session_id))

@chat_bp.route('/api/chat/sessions')
@require_auth
def get_all_sessions():
    """Get all chat sessions for the current user from database"""
    user = get_current_user()
    user_id = user['user_id']
    sessions = get_all_chat_sessions(user_id)
    return jsonify({'sessions': sessions})

@chat_bp.route('/api/chat/new', methods=['POST'])
@require_auth
def create_new_chat():
    """Create a new chat session for the current user in database"""
    user = get_current_user()
    user_id = user['user_id']
    session_id = create_chat_session(user_id=user_id)
    if session_id:
        return jsonify({'session_id': session_id})
    else:
        return jsonify({'error': 'Failed to create new chat session'}), 500

@chat_bp.route('/api/chat/clear/<session_id>', methods=['POST'])
@require_auth
def clear_chat_history_route(session_id):
    """Clear chat history for a session in database"""
    if clear_chat_history(session_id):
        return jsonify({'message': 'Chat history cleared'})
    else:
        return jsonify({'error': 'Failed to clear chat history'}), 500

@chat_bp.route('/api/chat/delete/<session_id>', methods=['DELETE'])
@require_auth
def delete_chat_session_route(session_id):
    """Delete a chat session from database"""
    if delete_chat_session(session_id):
        return jsonify({'message': 'Chat session deleted'})
    else:
        return jsonify({'error': 'Failed to delete chat session'}), 500

@chat_bp.route('/api/chat/rename/<session_id>', methods=['POST'])
@require_auth
def rename_chat_session(session_id):
    """Rename a chat session in database"""
    try:
        data = request.get_json()
        if not data:
            print(f"❌ No JSON data received for rename request")
            return jsonify({'error': 'No data provided'}), 400
        
        new_title = data.get('title', '').strip()
        
        if not new_title:
            print(f"❌ Empty title provided for session {session_id}")
            return jsonify({'error': 'Title cannot be empty'}), 400
        
        print(f"🔄 Attempting to rename session {session_id} to '{new_title}'")
        
        if update_session_title(session_id, new_title):
            print(f"✅ Successfully renamed session {session_id}")
            return jsonify({'message': 'Chat renamed successfully'})
        else:
            print(f"❌ Failed to rename session {session_id} - session not found or database error")
            return jsonify({'error': 'Failed to rename chat session - session may not exist'}), 404
    
    except Exception as e:
        print(f"❌ Exception in rename_chat_session: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500
