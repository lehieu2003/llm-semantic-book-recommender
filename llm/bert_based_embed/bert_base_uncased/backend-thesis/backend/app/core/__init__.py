"""
Core package

This package contains core functionality and configuration for the application.
It includes settings, configuration management, and other core utilities needed
across the application.
"""

from .config import settings
from .db import get_db, init_db
from .database import get_db_connection, get_connection_string

__all__ = ["settings", "get_db", "init_db", "get_db_connection", "get_connection_string"]
