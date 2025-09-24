"""
API Endpoints Package
"""
from .books import router as books_router
from .health import router as health_router
from .recommendations import router as recommendations_router
from .users import router as users_router
from .chats import router as chats_router
from .bookshelves import router as bookshelves_router
from .favorites import router as favorites_router
from .semantic import router as semantic_router

# Export the routers for use in the api.py file
__all__ = [
    "books_router",
    "health_router",
    "recommendations_router",
    "users_router",
    "chats_router",
    "bookshelves_router",
    "favorites_router",
    "semantic_router"
]