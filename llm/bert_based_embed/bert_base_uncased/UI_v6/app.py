import os
import sys
from flask import Flask
from dotenv import load_dotenv
import litellm # Added import

# Load environment variables at the very beginning
load_dotenv()

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'db'))
if DB_PATH not in sys.path:
    sys.path.append(DB_PATH)

# Import table creation functions from the db directory
from create_history_chat import create_chat_history_tables
from create_user import create_user_tables
from create_bookshelf import create_bookshelf_table
from create_favorite import create_favorites_table

# Import services and controllers
from services.embedding_service import init_bert_model
from controllers.user_admin_controller import auth_bp, user_bp, admin_bp
from controllers.chat_controller import chat_api_bp
from controllers.bookshelf_controller import bookshelf_api_bp
from controllers.favorites_controller import favorites_api_bp
from controllers.page_controller import pages_bp
from controllers.book_info_controller import book_info_bp

# Import configuration
import config

def create_app():
    """Application factory function."""
    app = Flask(__name__)

    # Load configuration from config.py
    app.config.from_object(config)

    # Configure LiteLLM API key
    if 'LITELLM_API_KEY' in app.config and app.config['LITELLM_API_KEY']:
        litellm.api_key = app.config['LITELLM_API_KEY']
        print("🔑 LiteLLM API key configured.")
    else:
        print("⚠️ LiteLLM API key not found in config or is empty. Search/generation functionality might be affected.")
    
    # Set secret key (already loaded into app.config by from_object)
    # app.secret_key = app.config['SECRET_KEY'] # This is redundant if using app.config.from_object

    # Initialize database tables
    # These functions should ideally be idempotent or handled by a migration tool
    print("🔧 Initializing database tables...")
    create_user_tables()
    create_chat_history_tables()
    create_bookshelf_table()
    create_favorites_table()
    print("✅ Database tables initialized (or already exist).")

    # Initialize services
    print(f"🤖 Loading BERT model: {app.config['BERT_MODEL_NAME']}")
    init_bert_model(app) # Pass the app context if the service needs it (e.g. for config)
    print("✅ BERT model loaded successfully.")

    # Register Blueprints
    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(user_bp, url_prefix='/api/user')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(chat_api_bp, url_prefix='/api/chat')
    app.register_blueprint(bookshelf_api_bp, url_prefix='/api/bookshelf')
    app.register_blueprint(favorites_api_bp, url_prefix='/api/favorites')
    app.register_blueprint(book_info_bp) # Already has /api prefix in its definition

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=app.config.get('DEBUG', True))