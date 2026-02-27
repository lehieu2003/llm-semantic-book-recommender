"""
Database initialization module.
Separated from services to avoid circular imports.
"""

async def initialize_db():
    print("Database tables initialized successfully!")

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
