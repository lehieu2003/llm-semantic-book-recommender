"""
Books routes for the LLM Semantic Book Recommender
"""
from flask import Blueprint, request, jsonify
from api.middleware.auth_middleware import require_auth
from services.book_service import search_books, get_book_recommendations

books_bp = Blueprint('books', __name__)

@books_bp.route('/api/books/search', methods=['GET'])
@require_auth
def api_search_books():
    """Search books by query."""
    query = request.args.get('q', '').strip()
    search_type = request.args.get('type', 'semantic')  # semantic, exact, thematic
    limit = request.args.get('limit', 5, type=int)
    
    if not query:
        return jsonify({'error': 'Search query is required'}), 400
    
    if limit > 20:  # Prevent excessive results
        limit = 20
    
    try:
        results = search_books(query, search_type, limit)
        return jsonify({
            'success': True,
            'books': results,
            'query': query,
            'search_type': search_type
        })
    except Exception as e:
        print(f"❌ Error in book search: {e}")
        return jsonify({'error': 'Search failed'}), 500

@books_bp.route('/api/books/recommendations', methods=['POST'])
@require_auth
def api_get_recommendations():
    """Get book recommendations based on user preferences."""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'Request data is required'}), 400
    
    preferences = data.get('preferences', {})
    limit = data.get('limit', 5)
    
    if limit > 20:
        limit = 20
        
    try:
        recommendations = get_book_recommendations(preferences, limit)
        return jsonify({
            'success': True,
            'recommendations': recommendations
        })
    except Exception as e:
        print(f"❌ Error getting recommendations: {e}")
        return jsonify({'error': 'Failed to get recommendations'}), 500
