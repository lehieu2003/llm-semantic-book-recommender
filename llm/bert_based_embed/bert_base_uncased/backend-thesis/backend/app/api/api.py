from fastapi import APIRouter

from app.api.endpoints.books import router as books_router
from app.api.endpoints.health import router as health_router
from app.api.endpoints.users import router as users_router
from app.api.endpoints.oauth import router as oauth_router
from app.api.endpoints.chats import router as chats_router
from app.api.endpoints.bookshelves import router as bookshelves_router
from app.api.endpoints.favorites import router as favorites_router
from app.api.endpoints.ratings import router as ratings_router
from app.api.endpoints.admin import router as admin_router
from app.api.endpoints.admin_books import router as admin_books_router
from app.api.endpoints.home import router as home_router
from app.api.endpoints.advanced_recommendations import router as advanced_recommendations_router
from app.api.endpoints.user_chats import router as user_chats_router
from app.api.endpoints.chat_based_recommendations import router as chat_based_recommendations_router
from app.api.endpoints.similarity_management import router as similarity_management_router
from app.api.endpoints.event_source import router as event_router
from app.api.endpoints.text_to_speech import router as tts_router
from app.api.endpoints.evaluation import router as evaluation_router

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(health_router, tags=["health"])
api_router.include_router(books_router, prefix="/books", tags=["books"])
api_router.include_router(advanced_recommendations_router, prefix="/advanced-recommendations", tags=["advanced-recommendations"])
api_router.include_router(chat_based_recommendations_router, prefix="/recommendations", tags=["chat-recommendations"])
api_router.include_router(similarity_management_router, prefix="/similarity", tags=["similarity-management"])
api_router.include_router(users_router, prefix="/users", tags=["users"])
api_router.include_router(oauth_router, prefix="/auth", tags=["oauth"])
api_router.include_router(chats_router, prefix="/chats", tags=["chats"])
api_router.include_router(bookshelves_router, prefix="/bookshelves", tags=["bookshelves"])
api_router.include_router(favorites_router, prefix="/favorites", tags=["favorites"])
api_router.include_router(ratings_router, prefix="/ratings", tags=["ratings"])

# Home and Search routes
api_router.include_router(home_router, prefix="/home", tags=["home"])

# User Chat Community routes
api_router.include_router(user_chats_router, prefix="/community", tags=["community"])

# Admin routes
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(admin_books_router, prefix="/admin", tags=["admin"])

# Event routes
api_router.include_router(event_router, prefix="/events", tags=["events"])
# text to speech route
api_router.include_router(tts_router, prefix="/tts", tags=["text-to-speech"])
# Evaluation routes
api_router.include_router(evaluation_router, prefix="/evaluation", tags=["evaluation"])