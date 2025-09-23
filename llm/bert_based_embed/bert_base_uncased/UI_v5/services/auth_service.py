"""
Authentication service for handling user authentication operations
"""
import sys
import os

# Import user functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'db')))
from create_user import (
    register_user as db_register_user,
    login_user as db_login_user,
    get_user_by_id as db_get_user_by_id,
    update_user_profile as db_update_user_profile,
    change_password as db_change_password,
    verify_jwt_token as db_verify_jwt_token
)

def register_user(username: str, email: str, password: str, full_name: str = None):
    """Register a new user."""
    try:
        result = db_register_user(username, email, password, full_name)
        return result
    except Exception as e:
        print(f"❌ Error in auth service register_user: {e}")
        return {'success': False, 'message': 'Registration failed'}

def login_user(username: str, password: str):
    """Authenticate user login."""
    try:
        result = db_login_user(username, password)
        return result
    except Exception as e:
        print(f"❌ Error in auth service login_user: {e}")
        return {'success': False, 'message': 'Login failed'}

def get_user_profile(user_id: str):
    """Get user profile by user ID."""
    try:
        result = db_get_user_by_id(user_id)
        return result
    except Exception as e:
        print(f"❌ Error in auth service get_user_profile: {e}")
        return {'success': False, 'message': 'Failed to get user profile'}

def update_user_profile(user_id: str, updates: dict):
    """Update user profile."""
    try:
        result = db_update_user_profile(user_id, updates)
        return result
    except Exception as e:
        print(f"❌ Error in auth service update_user_profile: {e}")
        return {'success': False, 'message': 'Failed to update profile'}

def change_user_password(user_id: str, current_password: str, new_password: str):
    """Change user password."""
    try:
        result = db_change_password(user_id, current_password, new_password)
        return result
    except Exception as e:
        print(f"❌ Error in auth service change_user_password: {e}")
        return {'success': False, 'message': 'Failed to change password'}

def verify_token(token: str):
    """Verify JWT token."""
    try:
        payload = db_verify_jwt_token(token)
        return payload
    except Exception as e:
        print(f"❌ Error in auth service verify_token: {e}")
        return None

def validate_user_data(username: str, email: str, password: str):
    """Validate user registration data."""
    errors = []
    
    # Username validation
    if not username or len(username.strip()) < 3:
        errors.append("Username must be at least 3 characters long")
    
    # Email validation (basic)
    if not email or '@' not in email:
        errors.append("Valid email address is required")
    
    # Password validation
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters long")
    
    return errors

def validate_login_data(username: str, password: str):
    """Validate user login data."""
    errors = []
    
    if not username or not username.strip():
        errors.append("Username is required")
    
    if not password:
        errors.append("Password is required")
    
    return errors
