from flask import Blueprint, jsonify, request, render_template, session
# Assuming db_utils.py and auth_utils.py are in the parent utils directory
from utils.db_utils import get_db_conn
from utils.auth_utils import require_auth, require_admin, get_current_user

# Assuming your db functions are accessible via sys.path.append in app.py
from create_user import (
    register_user, login_user, get_user_by_id, update_user_profile,
    get_all_users, update_user_role, admin_create_user, admin_toggle_user_status, 
    admin_update_user, admin_get_user_by_id, admin_delete_user, admin_reset_user_password
)

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')
user_bp = Blueprint('user', __name__, url_prefix='/api/user')
admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')

# --- Page Routes (Non-API) ---
# These will be in a separate home_controller.py or similar for page rendering

# --- Authentication API Endpoints ---
@auth_bp.route('/register', methods=['POST'])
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
            # Store user_id in session for backward compatibility or if not using JWT for session
            session['user_id'] = result['user']['user_id']
            
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error in register endpoint: {e}")
        return jsonify({'success': False, 'message': 'Registration failed'}), 500

@auth_bp.route('/login', methods=['POST'])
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
            session['user_id'] = result['user']['user_id']
            
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error in login endpoint: {e}")
        return jsonify({'success': False, 'message': 'Login failed'}), 500

@auth_bp.route('/logout', methods=['POST'])
@require_auth # Ensure user is logged in to log out
def api_logout(current_user):
    """Logout the current user."""
    session.pop('user_id', None)
    # If using JWT tokens, you might have a token blocklist mechanism here
    return jsonify({'success': True, 'message': 'Logged out successfully'})

@auth_bp.route('/profile')
@require_auth
def api_auth_profile(current_user):
    """Get current authenticated user profile."""
    # current_user is now passed by the decorator
    result = get_user_by_id(current_user['user_id'])
    return jsonify(result)

# --- User API Endpoints ---
@user_bp.route('/profile', methods=['PUT'])
@require_auth
def api_update_profile(current_user):
    """Update current user profile."""
    data = request.get_json()
    
    if not data:
        return jsonify({'success': False, 'error': 'No data provided'}), 400
    
    full_name = data.get('full_name')
    email = data.get('email')
    
    result = update_user_profile(current_user['user_id'], full_name=full_name, email=email)
    
    return jsonify(result)

# --- Admin API Endpoints (Users Management) ---
@admin_bp.route('/users')
@require_admin
def api_admin_get_all_users(current_admin_user):
    """Get all users (admin only)."""
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 20, type=int)
    offset = (page - 1) * limit
    
    result = get_all_users(limit=limit, offset=offset)
    return jsonify(result)

@admin_bp.route('/users/<user_id>/role', methods=['PUT'])
@require_admin
def api_admin_update_user_role(current_admin_user, user_id):
    """Update user role (admin only)."""
    data = request.get_json()
    new_role = data.get('role')
    
    if new_role not in ['user', 'admin']:
        return jsonify({'error': 'Invalid role'}), 400
    
    result = update_user_role(user_id, new_role)
    return jsonify(result)

@admin_bp.route('/users', methods=['POST'])
@require_admin
def api_admin_create_user(current_admin_user):
    """Create a new user (admin only)."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Add validation as needed
    result = admin_create_user(
        username=data.get('username', '').strip(), 
        email=data.get('email', '').strip(), 
        password=data.get('password', ''), 
        full_name=data.get('full_name', '').strip(), 
        role=data.get('role', 'user')
    )
    return jsonify(result), 201 if result.get('success') else 400

@admin_bp.route('/users/<user_id>', methods=['GET'])
@require_admin
def api_admin_get_user_by_id(current_admin_user, user_id):
    """Get user details by ID (admin only)."""
    result = admin_get_user_by_id(user_id)
    return jsonify(result)

@admin_bp.route('/users/<user_id>', methods=['PUT'])
@require_admin
def api_admin_update_user(current_admin_user, user_id):
    """Update user information (admin only)."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    result = admin_update_user(
        user_id, 
        username=data.get('username'), 
        email=data.get('email'), 
        full_name=data.get('full_name'), 
        role=data.get('role')
    )
    return jsonify(result)

@admin_bp.route('/users/<user_id>', methods=['DELETE'])
@require_admin
def api_admin_delete_user(current_admin_user, user_id):
    """Delete or deactivate user (admin only)."""
    soft_delete = request.args.get('soft', 'true').lower() == 'true'
    result = admin_delete_user(user_id, soft_delete=soft_delete)
    return jsonify(result)

@admin_bp.route('/users/<user_id>/toggle-status', methods=['POST'])
@require_admin
def api_admin_toggle_user_status(current_admin_user, user_id):
    """Toggle user active status (admin only)."""
    result = admin_toggle_user_status(user_id)
    return jsonify(result)

@admin_bp.route('/users/<user_id>/reset-password', methods=['POST'])
@require_admin
def api_admin_reset_user_password(current_admin_user, user_id):
    """Reset user password (admin only)."""
    data = request.get_json() or {}
    new_password = data.get('new_password')
    result = admin_reset_user_password(user_id, new_password=new_password)
    return jsonify(result)

@admin_bp.route('/stats')
@require_admin
def api_admin_stats(current_admin_user):
    """Get system statistics (admin only)."""
    conn = get_db_conn()
    if not conn:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT role, COUNT(*) FROM users WHERE is_active = TRUE GROUP BY role")
            user_stats = dict(cur.fetchall())
            cur.execute("SELECT COUNT(*) FROM books")
            total_books = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM chat_sessions_bert_base") # Make sure table name is correct
            total_sessions = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM chat_messages_bert_base") # Make sure table name is correct
            total_messages = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM users WHERE last_login > NOW() - INTERVAL '7 days' AND is_active = TRUE")
            active_users = cur.fetchone()[0]
            
        return jsonify({
            'success': True,
            'stats': {
                'users': {
                    'total': sum(user_stats.values()),
                    'admins': user_stats.get('admin', 0),
                    'regular_users': user_stats.get('user', 0),
                    'active_last_7_days': active_users
                },
                'books': {'total': total_books},
                'chat': {'total_sessions': total_sessions, 'total_messages': total_messages}
            }
        })
    except Exception as e:
        print(f"❌ Error getting admin stats: {e}")
        return jsonify({'error': 'Failed to get statistics'}), 500
    finally:
        if conn:
            conn.close()
