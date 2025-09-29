from fastapi import APIRouter

from app.api.endpoints.books import router as books_router
from app.api.endpoints.health import router as health_router
from app.api.endpoints.recommendations import router as recommendations_router
from app.api.endpoints.users import router as users_router
from app.api.endpoints.chats import router as chats_router
from app.api.endpoints.bookshelves import router as bookshelves_router
from app.api.endpoints.favorites import router as favorites_router
from app.api.endpoints.semantic import router as semantic_router
from app.api.endpoints.admin import router as admin_router
from app.api.endpoints.admin_books import router as admin_books_router
from app.api.endpoints.home import router as home_router
from app.api.endpoints.search import router as search_router
from app.api.endpoints.advanced_search import router as advanced_search_router
from app.api.endpoints.advanced_recommendations import router as advanced_recommendations_router

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(health_router, tags=["health"])
api_router.include_router(books_router, prefix="/books", tags=["books"])
api_router.include_router(recommendations_router, prefix="/recommendations", tags=["recommendations"])
api_router.include_router(advanced_recommendations_router, prefix="/advanced-recommendations", tags=["advanced-recommendations"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(chats_router, prefix="/chats", tags=["chats"])
api_router.include_router(bookshelves_router, prefix="/bookshelves", tags=["bookshelves"])
api_router.include_router(favorites_router, prefix="/favorites", tags=["favorites"])
api_router.include_router(semantic_router, prefix="/semantic", tags=["semantic"])

# Home and Search routes
api_router.include_router(home_router, prefix="/home", tags=["home"])
api_router.include_router(search_router, prefix="/search", tags=["search"])
api_router.include_router(advanced_search_router, prefix="/advanced-search", tags=["advanced-search"])

# Admin routes
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_books_router, prefix="/admin", tags=["admin"])
