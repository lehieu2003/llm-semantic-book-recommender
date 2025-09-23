"""
Main Flask application for the LLM Semantic Book Recommender
Refactored to use modular architecture with blueprints
"""

import os
import sys
from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, session, jsonify
import litellm

# Import blueprints
from api.routes.auth import auth_bp
from api.routes.chat import chat_bp
from api.routes.admin import admin_bp
from api.routes.books import books_bp

# Import middleware
from api.middleware.error_handler import register_error_handlers
from api.middleware.auth_middleware import get_current_user

# Import services for initialization
from services.embedding_service import initialize_embedding_model

# Import database initialization functions
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'db')))
from create_history_chat import create_chat_history_tables
from create_user import create_user_tables

# Load environment variables
load_dotenv()

class Config:
    """Application configuration"""
    SECRET_KEY = os.getenv('SECRET_KEY', 'your-secret-key-here-change-in-production')
    
    # Database configuration
    DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
    DB_NAME = os.getenv("DB_NAME", "postgres")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASS = os.getenv("DB_PASS")
    DB_PORT = os.getenv("DB_PORT", "5432")
    
    # Model configuration
    BERT_MODEL_NAME = "bert-base-uncased"
    GENERATION_MODEL = "gemini/gemini-2.0-flash"
    
    # LLM API configuration
    LITELLM_API_KEY = os.getenv("LITELLM_API_KEY")

def create_app():
    """Application factory pattern"""
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize LiteLLM
    if app.config['LITELLM_API_KEY']:
        litellm.api_key = app.config['LITELLM_API_KEY']
    
    # Initialize services
    initialize_services(app)
    
    # Initialize database tables
    initialize_database()
    
    # Register blueprints
    register_blueprints(app)
    
    # Register error handlers
    register_error_handlers(app)
    
    # Register main routes
    register_main_routes(app)
    
    return app

def initialize_services(app):
    """Initialize application services"""
    print(f"🤖 Initializing embedding service with model: {app.config['BERT_MODEL_NAME']}")
    try:
        # Initialize the embedding service
        initialize_embedding_model(app.config['BERT_MODEL_NAME'])
        print("✅ Embedding service initialized successfully")
    except Exception as e:
        print(f"❌ Error initializing embedding service: {e}")

def initialize_database():
    """Initialize database tables"""
    print("🔧 Initializing user and chat history tables...")
    try:
        create_user_tables()
        create_chat_history_tables()
        # Run database migrations
        from create_history_chat import migrate_add_user_id_column
        migrate_add_user_id_column()
        print("✅ Database tables initialized successfully")
    except Exception as e:
        print(f"❌ Error initializing database: {e}")

def register_blueprints(app):
    """Register all application blueprints"""
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(books_bp)
    
    print("✅ Blueprints registered successfully")

def register_main_routes(app):
    """Register main application routes"""
    
    @app.route('/')
    def home():
        """Main landing page - redirect based on authentication status"""
        user = get_current_user()
        if user:
            # Redirect to appropriate dashboard based on role
            if user.get('role') == 'admin':
                return redirect(url_for('admin.admin_dashboard'))
            else:
                return redirect(url_for('chat.chat_page'))
        else:
            return redirect(url_for('auth.login_page'))
    
    @app.route('/favicon.ico')
    def favicon():
        """Serve favicon"""
        return app.send_static_file('favicon.ico')
    
    @app.route('/health')
    def health_check():
        """Health check endpoint"""
        return jsonify({
            'status': 'healthy',
            'embedding_service_initialized': True,
            'database_initialized': True
        })
    
    @app.context_processor
    def inject_global_vars():
        """Inject global variables into all templates"""
        return {
            'current_user': get_current_user(),
            'app_name': 'LLM Semantic Book Recommender'
        }

# Create the Flask application
app = create_app()

if __name__ == '__main__':
    print("🚀 Starting LLM Semantic Book Recommender...")
    app.run(debug=True, host='0.0.0.0', port=5000)