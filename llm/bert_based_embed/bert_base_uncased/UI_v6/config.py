import os
from dotenv import load_dotenv

load_dotenv()

# Flask App Secret Key
SECRET_KEY = os.getenv('SECRET_KEY', 'your-secret-key-here-please-change')

# DB config
DB_HOST = os.getenv("DB_HOST", "db.gprayrwxepherjifncqm.supabase.co")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT", "5432")

# BERT model configuration
BERT_MODEL_NAME = os.getenv("BERT_MODEL_NAME", "bert-base-uncased")

# LLM model for generation
LITELLM_API_KEY = os.getenv("LITELLM_API_KEY")
GENERATION_MODEL = os.getenv("GENERATION_MODEL", "gemini/gemini-2.0-flash")

# Add other configurations here as needed
DEBUG = os.getenv("FLASK_DEBUG", "True").lower() == "true"
