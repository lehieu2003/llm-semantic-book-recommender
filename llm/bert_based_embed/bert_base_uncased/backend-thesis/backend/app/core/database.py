from psycopg_pool import ConnectionPool, AsyncConnectionPool
import psycopg
from psycopg.rows import dict_row
from contextlib import contextmanager, asynccontextmanager
import os
import logging
import asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

logger = logging.getLogger(__name__)

# Create SQLAlchemy declarative base

Base = declarative_base()
class DatabaseConnection:
    """Database connection manager for Supabase PostgreSQL (sync + async pool)."""

    def __init__(self):
        self.host = os.getenv('DB_HOST')
        self.database = os.getenv('DB_NAME')
        self.user = os.getenv('DB_USER')
        self.password = os.getenv('DB_PASS')
        self.port = os.getenv('DB_PORT')

        # Connection string
        self.conn_string = (
            f"postgresql://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )

        # Sync pool init OK (no event loop needed)
        self.sync_pool = ConnectionPool(
            conninfo=self.conn_string,
            min_size=1,
            max_size=8,
            timeout=10
        )

        # Async pool NOT created yet
        self.async_pool = None

    async def init_async_pool(self):
        """Initialize async pool only when event loop is running."""
        if self.async_pool is None:
            self.async_pool = AsyncConnectionPool(
                conninfo=self.conn_string,
                min_size=1,
                max_size=8,
                num_workers=2,
                timeout=10
            )
            await self.async_pool.open(wait=True)
            logger.info("Async DB connection pool initialized.")

    def get_connection_string(self):
        return self.conn_string

    # =====================
    # ASYNC CONNECTION
    # =====================
    @asynccontextmanager
    async def get_connection(self):
        """Get async pooled connection."""
        if self.async_pool is None:
            await self.init_async_pool()

        async with self.async_pool.connection() as conn:
            try:
                yield conn
            except Exception as e:
                logger.error(f"Async DB error: {e}")
                await conn.rollback()
                raise

    # =====================
    # SYNC CONNECTION
    # =====================
    @contextmanager
    def get_sync_connection(self):
        """Get sync pooled DB connection."""
        with self.sync_pool.connection() as conn:
            try:
                yield conn
            except Exception as e:
                logger.error(f"Sync DB error: {e}")
                conn.rollback()
                raise

_db_connection = DatabaseConnection()
SQLALCHEMY_DATABASE_URL = _db_connection.get_connection_string()
engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """Dependency to get a database connection"""
    # For async context manager
    return _db_connection.get_connection()

def get_db_connection():
    return _db_connection.get_connection()

def get_sync_db():
    return _db_connection.get_sync_connection()

def get_connection_string():
    return _db_connection.get_connection_string()

def get_db_session():
    """Dependency to get a SQLAlchemy session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
