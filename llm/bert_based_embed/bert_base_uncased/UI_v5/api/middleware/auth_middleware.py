"""
Authentication middleware for the LLM Semantic Book Recommender
"""
from flask import request, jsonify, session, redirect, url_for, flash, g, current_app
from functools import wraps
import jwt
from datetime import datetime, timedelta
import sys
import os

# Import user functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', '..', 'db')))
from create_user import get_user_by_id, verify_jwt_token

def get_current_user():
    """Get current authenticated user from session or JWT token."""
    # Check session first
    if 'user' in session:
        return session['user']
    
    # Check for auth token cookie
    auth_token = request.cookies.get('auth_token')
    if auth_token:
        payload = verify_jwt_token(auth_token)
        if payload:
            user_info = {
                'user_id': payload['user_id'],
                'username': payload['username'],
                'role': payload.get('role', 'user')
            }
            # Store in session for subsequent requests
            session['user'] = user_info
            return user_info
    
    # Check Authorization header for API requests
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
    
    return None

def require_auth(f):
    """Decorator to require authentication for routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        
        if not user:
            # Store the requested URL for redirecting after login
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
                # For AJAX requests, return 401 with JSON
                return jsonify({'error': 'Authentication required', 'redirect': url_for('auth.login_page')}), 401
            else:
                # For regular requests, redirect to login page with a return URL
                return_url = request.path
                flash('Please log in to access this page', 'warning')
                return redirect(url_for('auth.login_page', next=return_url))
        
        # Store user in g for the current request
        g.user = user
        return f(*args, **kwargs)
    
    return decorated_function

def require_admin(f):
    """Decorator to require admin role for routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user = get_current_user()
        
        if not user:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
                return jsonify({'error': 'Authentication required'}), 401
            return redirect(url_for('auth.login_page'))
        
        if user.get('role') != 'admin':
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
                return jsonify({'error': 'Admin privileges required'}), 403
            flash('You need admin privileges to access this page', 'danger')
            return redirect(url_for('home'))
        
        g.user = user
        return f(*args, **kwargs)
    
    return decorated_function

def create_auth_token(user, expiry_days=7):
    """Create a JWT token for the user"""
    payload = {
        'user_id': user['user_id'],
        'username': user['username'],
        'role': user.get('role', 'user'),
        'exp': datetime.utcnow() + timedelta(days=expiry_days),
        'iat': datetime.utcnow()
    }
    return jwt.encode(
        payload,
        current_app.config['SECRET_KEY'],
        algorithm='HS256'
    )
