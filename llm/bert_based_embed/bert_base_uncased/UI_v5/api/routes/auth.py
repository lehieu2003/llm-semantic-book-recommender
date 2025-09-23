"""
Authentication routes for the LLM Semantic Book Recommender
"""
from flask import Blueprint, request, jsonify, session, render_template, redirect, url_for, flash, make_response
from api.middleware.auth_middleware import require_auth, get_current_user, create_auth_token
import sys
import os

# Import user functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'db')))
from create_user import register_user, login_user, get_user_by_id, get_user_by_email, verify_password

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login_page():
    """Handle user login"""
    # If user is already logged in, redirect to home
    if get_current_user():
        return redirect(url_for('home'))
    
    # Get the next URL parameter (where to redirect after login)
    next_url = request.args.get('next', url_for('home'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = request.form.get('remember', 'off') == 'on'
        
        # Validate form data
        if not email or not password:
            flash('Please enter both email and password', 'danger')
            return render_template('pages/login.html', next=next_url)
        
        # Check user credentials
        user = get_user_by_email(email)
        if not user or not verify_password(password, user['password_hash']):
            flash('Invalid email or password', 'danger')
            return render_template('pages/login.html', next=next_url)
        
        # Create a simplified user object for session
        session_user = {
            'user_id': user['user_id'],
            'email': user['email'],
            'username': user['username'],
            'full_name': user['full_name'],
            'role': user['role']
        }
        
        # Store user in session
        session['user'] = session_user
        
        # Create JWT token if "remember me" is checked
        if remember:
            token = create_auth_token(session_user)
            
            # Prepare the response with redirect
            response = make_response(redirect(next_url))
            
            # Set cookie to expire in 7 days
            response.set_cookie(
                'auth_token',
                token,
                max_age=7 * 24 * 60 * 60,  # 7 days
                httponly=True,
                secure=request.is_secure,
                samesite='Lax'
            )
            
            return response
        
        # Redirect to home page or the requested page
        flash('Login successful', 'success')
        return redirect(next_url)
    
    # GET request - render login form
    return render_template('pages/login.html', next=next_url)

@auth_bp.route('/register')
def register_page():
    """Serve the register page."""
    return render_template('pages/register.html')

@auth_bp.route('/api/auth/register', methods=['POST'])
def api_register():
    """Register a new user."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
        
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        full_name = data.get('full_name', '').strip()
        
        result = register_user(username, email, password, full_name)
        
        if result['success']:
            # Store complete user object in session for web routes
            session_user = {
                'user_id': result['user']['user_id'],
                'username': result['user']['username'],
                'email': result['user']['email'],
                'full_name': result['user']['full_name'],
                'role': result['user']['role']
            }
            session['user'] = session_user
            
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error in register endpoint: {e}")
        return jsonify({'success': False, 'message': 'Registration failed'}), 500

@auth_bp.route('/api/auth/login', methods=['POST'])
def api_login():
    """Login a user."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
        
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        result = login_user(username, password)
        
        if result['success']:
            # Store complete user object in session for web routes
            session_user = {
                'user_id': result['user']['user_id'],
                'username': result['user']['username'],
                'email': result['user']['email'],
                'full_name': result['user']['full_name'],
                'role': result['user']['role']
            }
            session['user'] = session_user
            
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error in login endpoint: {e}")
        return jsonify({'success': False, 'message': 'Login failed'}), 500

@auth_bp.route('/api/auth/logout', methods=['POST'])
def api_logout():
    """Logout the current user."""
    # Clear all session data
    session.clear()
    
    # Create response
    response = jsonify({'success': True, 'message': 'Logged out successfully'})
    
    # Clear auth token cookie if it exists
    response.set_cookie('auth_token', '', expires=0, httponly=True, secure=request.is_secure, samesite='Lax')
    
    return response

@auth_bp.route('/api/auth/profile')
@require_auth
def api_profile():
    """Get current user profile."""
    user = get_current_user()
    result = get_user_by_id(user['user_id'])
    return jsonify(result)
