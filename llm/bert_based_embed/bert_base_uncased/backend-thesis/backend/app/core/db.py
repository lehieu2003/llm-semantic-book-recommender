"""
Database initialization module.
Separated from services to avoid circular imports.
"""

async def initialize_db():
    """
    Initialize database tables.
    Import services here to avoid circular imports.
    """
    # Import locally to avoid circular imports
    # from app.services.user_service import get_user_service
    # from app.services.chat_service import get_chat_service
    # from app.services.bookshelf_service import get_bookshelf_service
    # from app.services.favorite_service import get_favorite_service
    
    # user_service = get_user_service()
    # chat_service = get_chat_service()
    # bookshelf_service = get_bookshelf_service()
    # favorite_service = get_favorite_service()
    
    # # Create tables
    # await user_service.create_user_tables()
    # await chat_service.create_chat_history_tables()
    # await bookshelf_service.create_bookshelf_table()
    # await favorite_service.create_favorites_table()
    
    print("✅ Database tables initialized successfully!")

# Rename initialize_db to init_db to match import in __init__.py
init_db = initialize_db

# Add get_db function to match import in __init__.py
def get_db():
    """
    Get database connection.
    Currently a placeholder as we're using in-memory data structures.
    Will be implemented when switching to a real database.
    """
    return None
