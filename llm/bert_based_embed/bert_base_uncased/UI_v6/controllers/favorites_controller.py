from flask import Blueprint, jsonify, request, current_app
from utils.db_utils import get_db_conn
from utils.auth_utils import require_auth

from create_favorite import (
    get_user_favorites, add_book_to_favorites, update_favorite_item,
    remove_book_from_favorites
)


favorites_api_bp = Blueprint('favorites_api', __name__, url_prefix='/api/favorites')

@favorites_api_bp.route('/', methods=['GET'])
@require_auth
def api_get_user_favorites(current_user):
    """Get all favorites for the authenticated user."""
    user_id = current_user['user_id']
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    sort_by = request.args.get('sort_by', 'date_added') # e.g., 'date_added', 'title', 'rating'
    sort_order = request.args.get('sort_order', 'desc') # 'asc' or 'desc'
    tag_filter = request.args.get('tag')

    try:
        # Assuming get_user_favorites can handle pagination, sorting, and filtering
        favorites_data = get_user_favorites(
            user_id,
            page=page,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
            tag_filter=tag_filter
        )
        return jsonify(favorites_data)
    except Exception as e:
        current_app.logger.error(f"Error fetching user favorites: {e}")
        return jsonify({'success': False, 'message': 'Failed to retrieve favorites'}), 500

@favorites_api_bp.route('', methods=['POST']) # Changed from /add to match old app.py
@require_auth
def api_add_to_favorites(current_user):
    """Add a book to the authenticated user's favorites."""
    user_id = current_user['user_id']
    data = request.get_json()
    if not data or 'isbn13' not in data:
        return jsonify({'success': False, 'message': 'ISBN13 is required'}), 400

    isbn13 = data['isbn13']
    tags = data.get('tags') # Optional: list of strings
    notes = data.get('notes') # Optional: string

    try:
        result = add_book_to_favorites(user_id, isbn13, tags=tags, notes=notes)
        return jsonify(result)
    except Exception as e:
        current_app.logger.error(f"Error adding book to favorites: {e}")
        return jsonify({'success': False, 'message': 'Failed to add to favorites'}), 500

@favorites_api_bp.route('/<string:isbn13_or_fav_id>', methods=['PUT'])
@require_auth
def api_update_favorite(current_user, isbn13_or_fav_id):
    """Update tags or notes for a favorite book."""
    user_id = current_user['user_id']
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'No data provided for update'}), 400

    tags = data.get('tags') # List of strings or None to not update
    notes = data.get('notes') # String or None to not update

    if tags is None and notes is None:
        return jsonify({'success': False, 'message': 'No updatable fields provided (tags, notes)'}), 400

    try:
        # Assuming update_favorite_item uses isbn13 and user_id to identify the item
        # Or it might use a specific favorite_item_id if your DB schema has one.
        # If using favorite_item_id, the route might be /<int:favorite_id>
        result = update_favorite_item(user_id, isbn13_or_fav_id, tags=tags, notes=notes)
        return jsonify(result)
    except Exception as e:
        current_app.logger.error(f"Error updating favorite item: {e}")
        return jsonify({'success': False, 'message': 'Failed to update favorite'}), 500

@favorites_api_bp.route('/<string:isbn13>', methods=['DELETE']) # Changed from /remove/<isbn13> to match old app.py
@require_auth
def api_remove_from_favorites(current_user, isbn13):
    """Remove a book from the authenticated user's favorites."""
    user_id = current_user['user_id']
    try:
        result = remove_book_from_favorites(user_id, isbn13)
        return jsonify(result)
    except Exception as e:
        current_app.logger.error(f"Error removing book from favorites: {e}")
        return jsonify({'success': False, 'message': 'Failed to remove from favorites'}), 500

@favorites_api_bp.route('/check/<isbn13>', methods=['GET'])
@require_auth
def api_check_favorite(current_user, isbn13):
    """Check if a book is in the authenticated user's favorites."""
    user_id = current_user['user_id']
    # Assuming you have a function like is_book_favorited in create_favorite.py
    from create_favorite import is_book_favorited 
    try:
        favorited, details = is_book_favorited(user_id, isbn13)
        return jsonify({'success': True, 'is_favorited': favorited, 'details': details})
    except Exception as e:
        current_app.logger.error(f"Error checking favorite status: {e}")
        return jsonify({'success': False, 'message': 'Failed to check favorite status'}), 500

@favorites_api_bp.route('/stats', methods=['GET'])
@require_auth
def api_get_favorites_stats(current_user):
    """Get statistics for the authenticated user's favorites."""
    user_id = current_user['user_id']
    from create_favorite import get_favorites_stats # Assuming this function exists
    try:
        stats = get_favorites_stats(user_id)
        return jsonify(stats)
    except Exception as e:
        current_app.logger.error(f"Error getting favorites stats: {e}")
        return jsonify({'success': False, 'message': 'Failed to get favorites stats'}), 500

@favorites_api_bp.route('/tags/popular', methods=['GET'])
def api_get_popular_tags(): # Removed current_user
    """Get popular tags across all users or for the current user if applicable."""
    from create_favorite import get_popular_favorite_tags # Assuming this function exists
    limit = request.args.get('limit', 10, type=int)
    try:
    
        tags = get_popular_favorite_tags(limit=limit) 
        return jsonify({'success': True, 'popular_tags': tags})
    except Exception as e:
        current_app.logger.error(f"Error getting popular tags: {e}")
        return jsonify({'success': False, 'message': 'Failed to get popular tags'}), 500
