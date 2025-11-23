"""
Email verification schemas for user registration
"""
from pydantic import BaseModel, EmailStr
from typing import Optional

class EmailVerificationRequest(BaseModel):
    """Schema for email verification request."""
    token: str

class ResendVerificationRequest(BaseModel):
    """Schema for resending verification email."""
    email: EmailStr

class EmailVerificationResponse(BaseModel):
    """Schema for email verification response."""
    success: bool
    message: str
    user_id: Optional[int] = None
    username: Optional[str] = None