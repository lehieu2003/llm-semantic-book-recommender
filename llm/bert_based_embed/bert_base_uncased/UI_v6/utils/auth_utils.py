from flask import Blueprint, jsonify, request, render_template, session
from functools import wraps

# Assuming your db functions are accessible via sys.path.append in app.py
from create_user import get_user_by_id, verify_jwt_token

auth_utils_bp = Blueprint('auth_utils', __name__)

def get_current_user():
    """Get current user from JWT token in Authorization header or session."""
    # Check Authorization header first
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        payload = verify_jwt_token(token)
        if payload:
            return {
                'user_id': payload['user_id'],
                'username': payload['username'],
                'role': payload.get('role', 'user')
            }
    
    # Check session as fallback
    user_id = session.get('user_id')
    if user_id:
        user_info = get_user_by_id(user_id)
        if user_info and user_info.get('success'): # Check if user_info is not None and has 'success' key
            user_data = user_info.get('user')
            if user_data: # Check if user_data is not None
                return {
                    'user_id': user_id,
                    'username': user_data.get('username'),
                    'role': user_data.get('role')
                }
    
    return None

def require_auth(f):
    """Decorator to require authentication for routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Authentication required'}), 401
            return render_template('login.html', message="Please login to access this page", next_url=request.path), 401
        return f(user, *args, **kwargs) # Pass user to the decorated function
    return decorated_function

def require_admin(f):
    """Decorator to require admin role for routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Authentication required'}), 401
            return render_template('login.html', message="Please login to access this page", next_url=request.path), 401
        
        if user.get('role') != 'admin': # Use .get() for safer access
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Admin access required'}), 403
            return render_template('chat.html', error_message="You don't have permission to access the admin area."), 403
                
        return f(user, *args, **kwargs) # Pass user to the decorated function
    return decorated_function
