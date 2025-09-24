from flask import Blueprint, render_template
from utils.auth_utils import require_auth, require_admin

pages_bp = Blueprint('pages', __name__)

@pages_bp.route('/')
def home():
    """Serve the homepage."""
    return render_template('home_page.html')

@pages_bp.route('/login')
def login_page():
    """Serve the login page."""
    return render_template('login.html')

@pages_bp.route('/register')
def register_page():
    """Serve the register page."""
    return render_template('register.html')

@pages_bp.route('/book/<isbn13>')
def book_detail_page(isbn13):
    """Serve the book detail page."""
    return render_template('book_detail.html', isbn13=isbn13)

@pages_bp.route('/chat')
@require_auth
def chat_page(current_user):
    """Serve the chat page for authenticated users."""
    return render_template('chat.html')

@pages_bp.route('/profile')
@require_auth
def profile_page(current_user):
    """Serve the user profile page."""
    return render_template('profile.html')

@pages_bp.route('/my-books')
@require_auth
def my_books_page(current_user):
    """Serve the my books page."""
    # This template might not exist yet, assuming it will be created or is a placeholder
    return render_template('my_books.html')

@pages_bp.route('/favorites')
@require_auth
def favorites_page(current_user):
    """Serve the favorites page."""
    return render_template('favorites.html')

@pages_bp.route('/bookshelf')
@require_auth
def bookshelf_page(current_user):
    """Serve the bookshelf page."""
    return render_template('bookshelf.html')

@pages_bp.route('/admin')
@require_admin
def admin_dashboard(current_admin_user):
    """Serve admin dashboard."""
    return render_template('admin.html')

# Placeholder routes as per task description
@pages_bp.route('/library')
@require_auth # Assuming auth is required
def library_page(current_user):
    """Serve the library page."""
    return render_template('library.html') # Assuming library.html will exist

@pages_bp.route('/explore')
@require_auth
def explore_page(current_user): # Added current_user and @require_auth
    """Serve the explore page."""
    return render_template('explore.html') # Assuming explore.html will exist

@pages_bp.route('/category/<category_slug>')
@require_auth
def category_page(current_user, category_slug): # Added current_user and @require_auth
    """Serve the category page."""
    return render_template('category.html', category_slug=category_slug) # Assuming category.html will exist

@pages_bp.route('/bestsellers')
@require_auth
def bestsellers_page(current_user): # Added current_user and @require_auth
    """Serve the bestsellers page."""
    return render_template('bestsellers.html') # Assuming bestsellers.html will exist
