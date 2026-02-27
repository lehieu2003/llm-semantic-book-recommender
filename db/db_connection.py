"""
Database connection wrapper module.
Re-exports get_db_connection from the backend database module.
"""
import os
import sys

# Add backend path to import database module
_backend_path = os.path.join(
    os.path.dirname(__file__), 
    '..', 
    'llm', 
    'bert_based_embed', 
    'bert_base_uncased', 
    'backend-thesis', 
    'backend', 
    'app', 
    'core'
)
sys.path.insert(0, _backend_path)

from database import get_db_connection

__all__ = ['get_db_connection']
