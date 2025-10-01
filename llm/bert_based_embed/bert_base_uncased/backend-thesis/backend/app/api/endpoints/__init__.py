"""
API Endpoints Package
"""
from .books import router as books_router
from .health import router as health_router
from .advanced_recommendations import router as advanced_recommendations_router
from .users import router as users_router
from .chats import router as chats_router
from .bookshelves import router as bookshelves_router
from .favorites import router as favorites_router

# Export the routers for use in the api.py file
__all__ = [
    "books_router",
    "health_router",
    "advanced_recommendations_router",
    "users_router",
    "chats_router",
    "bookshelves_router",
    "favorites_router",
]