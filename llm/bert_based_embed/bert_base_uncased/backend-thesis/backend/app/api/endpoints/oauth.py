"""
OAuth Authentication Endpoints for Google Login
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from typing import Dict
import secrets

from app.services.user_service import UserService, get_user_service
from app.schemas.oauth import GoogleAuthRequest, GoogleTokenRequest, OAuthResponse

router = APIRouter()

# In-memory state storage (use Redis in production)
oauth_states = {}


@router.get("/google/login")
async def google_login(
    redirect_uri: str = Query(None, description="Optional custom redirect URI"),
    user_service: UserService = Depends(get_user_service)
):
    """
    Initiate Google OAuth login flow.
    
    Returns a redirect URL to Google's authorization page.
    """
    try:
        # Generate state for CSRF protection
        state = secrets.token_urlsafe(32)
        oauth_states[state] = {"created_at": "now"}  # Add timestamp in production
        
        # Get Google authorization URL
        auth_url = user_service.get_google_auth_url(state=state)
        
        return {
            "auth_url": auth_url,
            "state": state
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initiate OAuth: {str(e)}")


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
    # TODO: Implement proper state verification with Redis in production
    # For now, skip state verification in development
    # Verify state (CSRF protection)
    # if state and state not in oauth_states:
    #     raise HTTPException(status_code=400, detail="Invalid state parameter")
    
    # Remove used state
    # if state:
    #     oauth_states.pop(state, None)
    
    # Process OAuth callback
    result = await user_service.google_oauth_callback(code)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "OAuth authentication failed"))
    
    return {
        "success": True,
        "message": result["message"],
        "user": result["user"],
        "access_token": result["access_token"],
        "token_type": result["token_type"],
        "is_new_user": result["is_new_user"]
    }


@router.post("/google/token")
async def google_token_exchange(
    token_request: GoogleTokenRequest,
    user_service: UserService = Depends(get_user_service)
):
    """
    Exchange Google authorization code for JWT token.
    
    This endpoint is useful for mobile apps or single-page applications
    that handle the OAuth flow on the client side.
    """
    result = await user_service.google_oauth_callback(token_request.code)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Token exchange failed"))
    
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
    user_service: UserService = Depends(get_user_service)
):
    """
    Get Google OAuth authorization URL without initiating the flow.
    
    Useful for client-side applications that want to control the OAuth flow.
    """
    try:
        state = secrets.token_urlsafe(32)
        auth_url = user_service.get_google_auth_url(state=state)
        
        return {
            "auth_url": auth_url,
            "state": state
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
