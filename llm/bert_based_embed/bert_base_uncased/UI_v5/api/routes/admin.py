"""
Admin routes for the LLM Semantic Book Recommender
"""
from flask import Blueprint, request, jsonify, render_template
from api.middleware.auth_middleware import require_admin
from services.book_service import get_books_paginated, get_book_by_isbn, add_new_book, delete_book_by_isbn
import sys
import os

# Import user functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', '..', 'db')))
from create_user import get_all_users, update_user_role

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/admin')
@require_admin
def admin_dashboard():
    """Serve admin dashboard."""
    return render_template('pages/admin.html')

@admin_bp.route('/api/admin/users')
@require_admin
def api_get_all_users():
    """Get all users (admin only)."""
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 20, type=int)
    offset = (page - 1) * limit
    
    result = get_all_users(limit=limit, offset=offset)
    return jsonify(result)

@admin_bp.route('/api/admin/users/<user_id>/role', methods=['PUT'])
@require_admin
def api_update_user_role(user_id):
    """Update user role (admin only)."""
    data = request.get_json()
    new_role = data.get('role')
    
    if new_role not in ['user', 'admin']:
        return jsonify({'error': 'Invalid role'}), 400
    
    result = update_user_role(user_id, new_role)
    return jsonify(result)

@admin_bp.route('/api/admin/stats')
@require_admin
def api_admin_stats():
    """Get system statistics (admin only)."""
    from services.book_service import get_admin_stats
    stats = get_admin_stats()
    return jsonify(stats)

@admin_bp.route('/api/admin/books')
@require_admin
def api_get_books():
    """Get all books with pagination and search (admin only)."""
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 25, type=int)
    search = request.args.get('search', '').strip()
    
    result = get_books_paginated(page, limit, search)
    return jsonify(result)

@admin_bp.route('/api/admin/books/<isbn13>')
@require_admin
def api_get_book_detail(isbn13):
    """Get detailed information about a specific book (admin only)."""
    result = get_book_by_isbn(isbn13)
    return jsonify(result)

@admin_bp.route('/api/admin/books', methods=['POST'])
@require_admin
def api_add_book():
    """Add a new book (admin only)."""
    data = request.get_json()
    
    required_fields = ['isbn13', 'title', 'authors']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'error': f'{field} is required'}), 400
    
    result = add_new_book(data)
    return jsonify(result)

@admin_bp.route('/api/admin/books/<isbn13>', methods=['DELETE'])
@require_admin
def api_delete_book(isbn13):
    """Delete a book (admin only)."""
    result = delete_book_by_isbn(isbn13)
    return jsonify(result)
