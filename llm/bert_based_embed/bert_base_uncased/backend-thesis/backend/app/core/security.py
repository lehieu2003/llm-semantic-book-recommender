"""
Security utilities for the application
"""
import jwt
from typing import Optional, Dict, Any

# Import settings from your config
from app.core.config import settings

def validate_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Validate a JWT token
    
    Args:
        token: The JWT token string
        
    Returns:
        The decoded token payload if valid, None otherwise
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except jwt.PyJWTError:
        return None