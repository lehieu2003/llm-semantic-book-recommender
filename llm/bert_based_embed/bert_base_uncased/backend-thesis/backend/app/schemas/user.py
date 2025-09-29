from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    """
    Enum for user roles.
    """
    USER = "user"
    ADMIN = "admin"

class UserBase(BaseModel):
    """
    Base schema for user data.
    """
    username: str
    email: EmailStr
    full_name: Optional[str] = None

class UserCreate(UserBase):
    """
    Schema for creating a new user.
    """
    password: str = Field(..., min_length=8)

class UserLogin(BaseModel):
    """
    Schema for user login.
    """
    username: str
    password: str

class UserUpdate(BaseModel):
    """
    Schema for updating user data.
    """
    username: Optional[str] = None
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None
    role: Optional[str] = None

class PasswordChange(BaseModel):
    """
    Schema for changing password.
    """
    current_password: str
    new_password: str = Field(..., min_length=8)

class UserInDB(UserBase):
    """
    Schema for user data stored in the database.
    """
    user_id: str
    role: UserRole = UserRole.USER
    is_active: bool = True
    last_login: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

class User(UserBase):
    """
    Schema for user data returned to the client.
    """
    user_id: str
    role: UserRole
    is_active: bool

class Token(BaseModel):
    """
    Schema for authentication token.
    """
    access_token: str
    token_type: str

class TokenPayload(BaseModel):
    """
    Schema for token payload.
    """
    user_id: str
    username: str
    role: UserRole
    exp: Optional[int] = None
