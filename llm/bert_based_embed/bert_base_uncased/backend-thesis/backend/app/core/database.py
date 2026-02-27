"""
Database connection module.
Separated from db.py to avoid circular imports.
Provides both sync and async database connections.
"""
import os
import psycopg
from psycopg.rows import dict_row
from contextlib import asynccontextmanager
import logging
from typing import AsyncGenerator
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

# Create SQLAlchemy declarative base
Base = declarative_base()

class DatabaseConnection:
    """Database connection manager for Supabase PostgreSQL"""
    
    def __init__(self):
        self.host = os.getenv('DB_HOST', 'db.gprayrwxepherjifncqm.supabase.co')
        self.database = os.getenv('DB_NAME', 'postgres')
        self.user = os.getenv('DB_USER', 'postgres')
        self.password = os.getenv('DB_PASS')
        self.port = os.getenv('DB_PORT', '5432')
    
    def get_connection_string(self) -> str:
        """Get PostgreSQL connection string for async libraries"""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
    
    def get_sync_connection(self):
        """Get synchronous database connection (for db scripts)"""
        try:
            conn = psycopg.connect(
                host=self.host,
                dbname=self.database,
                user=self.user,
                password=self.password,
                port=self.port
            )
            return conn
        except psycopg.OperationalError as e:
            logger.error(f"Database connection error: {e}")
            print(f"❌ Database connection error: {e}")
            raise
    
    @asynccontextmanager
    async def get_connection(self) -> AsyncGenerator:
        """Get async database connection with context manager"""
        conn = None
        try:
            conn = await psycopg.AsyncConnection.connect(
                host=self.host,
                dbname=self.database,
                user=self.user,
                password=self.password,
                port=self.port,
                row_factory=dict_row
            )
            yield conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            if conn:
                await conn.rollback()
            raise
        finally:
            if conn:
                await conn.close()

# Global instance
_db_connection = DatabaseConnection()

# SQLAlchemy setup
SQLALCHEMY_DATABASE_URL = _db_connection.get_connection_string()
engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db_connection():
    """Get synchronous database connection (for db scripts and sync operations)"""
    return _db_connection.get_sync_connection()

def get_async_db_connection():
    """Get async database connection context manager"""
    return _db_connection.get_connection()

def get_connection_string():
    """Get connection string for async libraries"""
    return _db_connection.get_connection_string()

def get_db():
    """Dependency to get a database connection"""
    # For async context manager
    return _db_connection.get_connection()

def get_db_session():
    """Dependency to get a SQLAlchemy session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()