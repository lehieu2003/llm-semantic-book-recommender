from pydantic_settings import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    """
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Book Recommendation API"
    PROJECT_DESCRIPTION: str = "API for semantic book recommendations using BERT embeddings"
    VERSION: str = "1.0.0"
    
    # CORS settings
    BACKEND_CORS_ORIGINS: List[str] = ["*"]
    
    # Path settings
    EMBEDDINGS_PATH: Optional[str] = None
    BOOKS_DATA_PATH: Optional[str] = None
    
    # API Keys
    HUGGINGFACEHUB_API_TOKEN: Optional[str] = None
    MISTRAL_API_KEY: Optional[str] = None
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
    
    # Server settings
    BASE_URL: str = "http://localhost:8000"
    
    # BERT model configuration
    BERT_MODEL_NAME: str = "intfloat/multilingual-e5-large"  # Better model for semantic search
    EMBEDDING_DIMENSION: int = 1024  # Dimension for paraphrase-MiniLM-L6-v2
    
    # Search settings
    SEMANTIC_SEARCH_THRESHOLD: float = 0.5
    MAX_SEARCH_RESULTS: int = 50
    DEFAULT_SEARCH_LIMIT: int = 10
    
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
