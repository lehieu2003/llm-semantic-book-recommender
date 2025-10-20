from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
from app.services.user_service import UserService, get_user_service
from dotenv import load_dotenv
import psycopg
import traceback

security = HTTPBearer()

load_dotenv()

# Database configuration
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_PORT = os.getenv("DB_PORT")

# Import the SQLAlchemy session dependency
from app.core.database import get_db_session

def get_db_connection():
    """Create and return a database connection."""
    try:
        conn = psycopg.connect(
            host=DB_HOST,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            port=DB_PORT
        )
        return conn
    except psycopg.OperationalError as e:
        print(f"Error connecting to database: {e}")
        traceback.print_exc()
        return None

# Alias get_db to get_db_session for compatibility with existing code
get_db = get_db_session

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user_service: UserService = Depends(get_user_service)
):
    """
    Dependency to get current authenticated user from token.
    
    Args:
        credentials: HTTP Authorization credentials
        user_service: UserService instance
        
    Returns:
        User information if authenticated
        
    Raises:
        HTTPException: If authentication fails
    """
    token = credentials.credentials
    payload = await user_service.verify_jwt_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token format",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Get user details
    user_result = await user_service.get_user_by_id(user_id)
    
    if not user_result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = user_result.get("user", {})
    
    # Check if user is active
    if not user.get("is_active", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user

async def get_admin_user(
    current_user: dict = Depends(get_current_user)
):
    """
    Dependency to ensure user has admin role.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        User information if admin
        
    Raises:
        HTTPException: If user is not an admin
    """
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions. Admin role required.",
        )
    
    return current_user
