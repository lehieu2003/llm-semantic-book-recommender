from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
import logging
from pathlib import Path

from app.core.config import settings
from app.core.db import initialize_db
from app.api.api import api_router
from app.services.embedding_service import init_bert_model
from app.core.database import _db_connection
# Setup logging

# Create logs directory if it doesn't exist
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# Configure logging to write to both file and console
log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Create file handler
file_handler = logging.FileHandler(logs_dir / "app.log", encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter(log_format))

# Create console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(logging.Formatter(log_format))

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format=log_format,
    handlers=[file_handler, console_handler]
)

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

# Import SQLAlchemy components
from app.core.database import engine, Base

# Initialize database tables on startup
@app.on_event("startup")
async def startup_db_client():
    """Initialize database tables and services on startup."""
    logger.info("🚀 Starting up Book Recommendation API...")
    
    # Create SQLAlchemy tables
    logger.info("📊 Creating SQLAlchemy tables...")
    # Base.metadata.create_all(bind=engine)
    
    # Initialize database
    logger.info("📊 Initializing database...")
    await initialize_db()
    
    # Initialize BERT model
    logger.info("🤖 Initializing BERT embedding model...")
    init_bert_model()
    
    logger.info("🎉 Startup completed successfully!")
    
    await _db_connection.init_async_pool()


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
