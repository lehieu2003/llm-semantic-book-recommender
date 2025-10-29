"""
OAuth Schemas for Google Authentication
"""
from pydantic import BaseModel, EmailStr
from typing import Optional


class GoogleAuthRequest(BaseModel):
    """
    Schema for Google OAuth authorization request.
    """
    redirect_uri: Optional[str] = None


class GoogleTokenRequest(BaseModel):
    """
    Schema for exchanging authorization code for tokens.
    """
    code: str
    redirect_uri: Optional[str] = None


class GoogleUserInfo(BaseModel):
    """
    Schema for Google user information.
    """
    id: str
    email: EmailStr
    verified_email: bool
    name: Optional[str] = None
    given_name: Optional[str] = None
    family_name: Optional[str] = None
    picture: Optional[str] = None
    locale: Optional[str] = None


class OAuthResponse(BaseModel):
    """
    Schema for OAuth authentication response.
    """
    success: bool
    message: str
    user: Optional[dict] = None
    access_token: Optional[str] = None
    token_type: str = "bearer"
    is_new_user: bool = False
