"""
Database connection module.
Separated from db.py to avoid circular imports.
"""
import os
import psycopg
from psycopg.rows import dict_row
from contextlib import asynccontextmanager
import logging
from typing import AsyncGenerator

logger = logging.getLogger(__name__)

class DatabaseConnection:
    """Database connection manager for Supabase PostgreSQL"""
    
    def __init__(self):
        self.host = os.getenv('DB_HOST')
        self.database = os.getenv('DB_NAME')
        self.user = os.getenv('DB_USER')
        self.password = os.getenv('DB_PASS')
        self.port = os.getenv('DB_PORT', 5432)
    
    def get_connection_string(self) -> str:
        """Get PostgreSQL connection string for async libraries"""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
    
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

def get_db_connection():
    """Get database connection context manager"""
    return _db_connection.get_connection()

def get_connection_string():
    """Get connection string for async libraries"""
    return _db_connection.get_connection_string()