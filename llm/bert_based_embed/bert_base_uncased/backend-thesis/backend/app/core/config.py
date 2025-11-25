from pydantic_settings import BaseSettings
from typing import List, Optional
import dotenv
import os

dotenv.load_dotenv()

API_KEY = os.getenv("API_KEY")
SEARCH_ENGINE_ID = os.getenv("SEARCH_ENGINE_ID")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Book Recommendation API"
    PROJECT_DESCRIPTION: str = "API for smart book recommendation system"
    VERSION: str = "1.0.0"
    
    # CORS settings
    BACKEND_CORS_ORIGINS: List[str] = ["*"]
    
    # Path settings
    EMBEDDINGS_PATH: Optional[str] = None
    BOOKS_DATA_PATH: Optional[str] = None
    
    # API Keys
    HUGGINGFACEHUB_API_TOKEN: Optional[str] = None
    MISTRAL_API_KEY: Optional[str] = None
    
    # Supabase settings
    SUPABASE_URL: str = os.getenv("SUPABASE_URL")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY")
    LITELLM_API_KEY: Optional[str] = None
    
    # Database settings
    DB_HOST: str = "db.gprayrwxepherjifncqm.supabase.co"
    DB_NAME: str = "postgres"
    DB_USER: str = "postgres"
    DB_PASS: Optional[str] = None
    DB_PORT: str = "5432"
    
    # JWT Settings
    JWT_SECRET: str = "your-jwt-secret-key-change-this"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    
    # Google OAuth Settings
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    # GOOGLE_REDIRECT_URI: str = "https://gprayrwxepherjifncqm.supabase.co/auth/v1/callback"
    
    # Server settings
    BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:5173"
    
    # BERT model configuration
    BERT_MODEL_NAME: str = "intfloat/multilingual-e5-large" 
    # EMBEDDING_MODEL_NAME: str = "BAAI/bge-m3"
    # EMBEDDING_MODEL_NAME: str = "bert-base-uncased"
    # EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    # EMBEDDING_MODEL_NAME: str = "mistral-embed"
    
    EMBEDDING_DIMENSION: int = 1024  
    
    # Search settings
    SEMANTIC_SEARCH_THRESHOLD: float = 0.5
    MAX_SEARCH_RESULTS: int = 50
    DEFAULT_SEARCH_LIMIT: int = 10
    
    # Google search API settings
    GOOGLE_API_KEY: Optional[str] = API_KEY
    GOOGLE_CSE_ID: Optional[str] = SEARCH_ENGINE_ID
    
    GROQ_API_KEY: Optional[str] = GROQ_API_KEY 
    
    # Embedding cache settings
    EMBEDDING_CACHE_SIZE: int = 1000
    EMBEDDING_BATCH_SIZE: int = 32
    
    # Chat settings
    MAX_CHAT_HISTORY: int = 100
    CHAT_CONTEXT_WINDOW: int = 5  # Number of recent messages to include in context
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"  # Ignore extra fields in .env file

# Create a settings instance
settings = Settings()
