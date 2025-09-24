from fastapi import FastAPI
from dotenv import load_dotenv

# Load biến môi trường từ file .env
load_dotenv()
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import asyncio
import os
import logging

from app.core.config import settings
from app.core.db import initialize_db
from app.api.api import api_router
from app.services.embedding_service import init_bert_model

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app instance
app = FastAPI(
    title=settings.PROJECT_NAME,
    description=settings.PROJECT_DESCRIPTION,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add API router
app.include_router(api_router, prefix=settings.API_V1_STR)

# Mount static files directory
static_dir = os.path.join("app", "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Initialize database tables on startup
@app.on_event("startup")
async def startup_db_client():
    """Initialize database tables and services on startup."""
    logger.info("🚀 Starting up Book Recommendation API...")
    
    # Initialize database
    logger.info("📊 Initializing database...")
    await initialize_db()
    
    # Initialize BERT model
    logger.info("🤖 Initializing BERT embedding model...")
    success = await init_bert_model()
    if success:
        logger.info("✅ BERT model initialized successfully")
    else:
        logger.warning("⚠️ Failed to initialize BERT model")
    
    logger.info("🎉 Startup completed successfully!")

# Root endpoint
@app.get("/")
async def root():
    """
    Root endpoint with welcome message.
    """
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        "docs": "/docs",
        "version": settings.VERSION
    }
