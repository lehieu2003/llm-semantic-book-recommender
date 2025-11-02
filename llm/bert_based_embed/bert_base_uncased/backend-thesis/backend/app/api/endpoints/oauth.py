"""
OAuth Authentication Endpoints for Google Login
"""
import os
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from typing import Dict
import secrets

from app.services.user_service import UserService, get_user_service
from app.schemas.oauth import GoogleAuthRequest, GoogleTokenRequest, OAuthResponse

router = APIRouter()

# In-memory state storage (use Redis in production)
oauth_states = {}

GOOGLE_REDIRECT_URI_ANDROID = os.getenv("GOOGLE_REDIRECT_URI_ANDROID")

@router.get("/google/callback")
async def google_callback(
    code: str = Query(..., description="Authorization code from Google"),
    state: str = Query(None, description="State parameter for CSRF protection"),
    user_service: UserService = Depends(get_user_service)
):
    """
    Handle Google OAuth callback.
    
    Exchanges the authorization code for user information and creates/logs in the user.
    """
    # Get redirect_uri from state storage
    redirect_uri = None
    if state and state in oauth_states:
        redirect_uri = oauth_states[state].get("redirect_uri")
        oauth_states.pop(state, None)  # Remove used state
    
    # Process OAuth callback with matching redirect_uri
    result = await user_service.google_oauth_callback(code, redirect_uri=GOOGLE_REDIRECT_URI_ANDROID if redirect_uri and any(redirect_uri.startswith(prefix) for prefix in ["smartbookapp://", "com.bookapp://", "android:"]) else redirect_uri)

    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "OAuth authentication failed"))
    
    android_prefix = any(redirect_uri and redirect_uri.startswith(prefix) for prefix in ["smartbookapp://", "com.bookapp://", "android:"])
    
    print(f"📱 Redirecting Android client with token to: {redirect_uri}")

    if android_prefix:
        print(f"📱 Redirecting Android client with token to: {redirect_uri}")
        # For Android clients, return JSON response
        return RedirectResponse(url=f"{redirect_uri}?access_token={result['access_token']}&token_type={result['token_type']}&is_new_user={str(result['is_new_user']).lower()}")
    
    
    return {
        "success": True,
        "message": result["message"],
        "user": result["user"],
        "access_token": result["access_token"],
        "token_type": result["token_type"],
        "is_new_user": result["is_new_user"]
    }

@router.get("/google/url")
async def get_google_auth_url(
    redirect_uri: str = Query(None, description="Custom redirect URI (frontend callback URL)"),
    user_service: UserService = Depends(get_user_service)
):
    """
    Get Google OAuth authorization URL.
    
    Params:
        redirect_uri: Optional. Frontend callback URL where Google will redirect after auth.
                     Example: http://localhost:5173/auth/google/callback
                     If not provided, uses backend callback URL from .env
    
    Returns:
        auth_url: URL to redirect user to Google OAuth consent screen
        state: CSRF protection token (frontend should save and verify later)
    """
    try:
        state = secrets.token_urlsafe(32)
        oauth_states[state] = {
            "created_at": "now",
            "redirect_uri": redirect_uri  # Save redirect_uri with state
        }
        
        # Pass redirect_uri to service method
        auth_url = user_service.get_google_auth_url(
            state=state,
            redirect_uri=GOOGLE_REDIRECT_URI_ANDROID if redirect_uri and any(redirect_uri.startswith(prefix) for prefix in ["smartbookapp://", "com.bookapp://", "android:"]) else redirect_uri
        )
        
        return {
            "auth_url": auth_url,
            "state": state
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
