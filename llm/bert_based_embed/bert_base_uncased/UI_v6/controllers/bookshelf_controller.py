from flask import Blueprint, jsonify, request, render_template
import psycopg
# Assuming db_utils.py and auth_utils.py are in the parent utils directory
from utils.db_utils import get_db_conn
from utils.auth_utils import require_auth, get_current_user # Assuming get_current_user is in auth_utils

# Assuming your db functions are accessible via sys.path.append in app.py
from create_bookshelf import (
    get_user_bookshelf, add_book_to_bookshelf, update_bookshelf_item, 
    remove_book_from_bookshelf, get_bookshelf_stats
)

bookshelf_api_bp = Blueprint('bookshelf_api', __name__, url_prefix='/api/bookshelf')

@bookshelf_api_bp.route('', methods=['GET'])
@require_auth
def api_get_user_bookshelf(current_user):
    """Get user's bookshelf."""
    try:
        user_id = current_user['user_id']
        status = request.args.get('status')  # Optional filter by status
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        result = get_user_bookshelf(user_id, status=status, limit=limit, offset=offset)
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error getting user bookshelf: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bookshelf_api_bp.route('', methods=['POST'])
@require_auth
def api_add_to_bookshelf(current_user):
    """Add a book to user's bookshelf."""
    try:
        user_id = current_user['user_id']
        data = request.get_json()
        isbn13 = data.get('isbn13')
        status = data.get('status', 'want_to_read')
        # progress = data.get('progress', 0) # Progress seems to be part of update, not initial add
        notes = data.get('notes', '')
        personal_rating = data.get('personal_rating')

        if not isbn13:
            return jsonify({'success': False, 'error': 'ISBN13 is required'}), 400
        
        if status not in ['want_to_read', 'currently_reading', 'read']:
            return jsonify({'success': False, 'error': 'Invalid status'}), 400
        
        result = add_book_to_bookshelf(
            user_id=user_id,
            isbn13=isbn13,
            status=status,
            notes=notes,
            personal_rating=personal_rating
        )
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error adding to bookshelf: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bookshelf_api_bp.route('/<isbn13>', methods=['GET'])
@require_auth
def api_check_bookshelf_item(current_user, isbn13):
    """Check if a book is in user's bookshelf and get its details."""
    try:
        user_id = current_user['user_id']
        conn = get_db_conn()
        if not conn:
            return jsonify({'success': False, 'error': 'Database connection failed'}), 500
        
        try:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur: # Use dict_row for easier access
                cur.execute("""
                    SELECT id, status, progress, notes, personal_rating, 
                           date_started, date_finished, added_at, updated_at
                    FROM bookshelf 
                    WHERE user_id = %s AND isbn13 = %s
                """, (user_id, isbn13))
                
                item = cur.fetchone()
                if item:
                    # Convert datetime objects to ISO format string if they exist
                    for key in ['date_started', 'date_finished', 'added_at', 'updated_at']:
                        if item[key] and hasattr(item[key], 'isoformat'):
                            item[key] = item[key].isoformat()
                    return jsonify({
                        'success': True,
                        'in_bookshelf': True,
                        'bookshelf_item': item
                    })
                else:
                    return jsonify({
                        'success': True,
                        'in_bookshelf': False,
                        'bookshelf_item': None
                    })
        finally:
            if conn:
                conn.close()
    except Exception as e:
        print(f"❌ Error checking bookshelf item: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bookshelf_api_bp.route('/<isbn13>', methods=['PUT'])
@require_auth
def api_update_bookshelf_item(current_user, isbn13):
    """Update a bookshelf item."""
    try:
        user_id = current_user['user_id']
        data = request.get_json()
        
        result = update_bookshelf_item(
            user_id=user_id,
            isbn13=isbn13,
            status=data.get('status'),
            progress=data.get('progress'), # Make sure this is handled in your db function
            notes=data.get('notes'),
            personal_rating=data.get('personal_rating'),
            date_started=data.get('date_started'),
            date_finished=data.get('date_finished')
        )
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error updating bookshelf item: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bookshelf_api_bp.route('/<isbn13>', methods=['DELETE'])
@require_auth
def api_remove_from_bookshelf(current_user, isbn13):
    """Remove a book from user's bookshelf."""
    try:
        user_id = current_user['user_id']
        result = remove_book_from_bookshelf(user_id, isbn13)
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error removing from bookshelf: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bookshelf_api_bp.route('/stats', methods=['GET'])
@require_auth
def api_get_bookshelf_stats(current_user):
    """Get user's bookshelf statistics."""
    try:
        user_id = current_user['user_id']
        result = get_bookshelf_stats(user_id)
        return jsonify(result)
    except Exception as e:
        print(f"❌ Error getting bookshelf stats: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
