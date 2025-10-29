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
    redirect_uri: str = Query(None, description="Custom redirect URI (frontend callback URL)"),
    user_service: UserService = Depends(get_user_service)
):
    """
    Initiate Google OAuth login flow.
    
    Returns a redirect URL to Google's authorization page.
    """
    try:
        # Generate state for CSRF protection
        state = secrets.token_urlsafe(32)
        oauth_states[state] = {
            "created_at": "now",
            "redirect_uri": redirect_uri
        }
        
        # Get Google authorization URL with custom redirect_uri
        auth_url = user_service.get_google_auth_url(
            state=state,
            redirect_uri=redirect_uri
        )
        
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
    # Get redirect_uri from state storage
    redirect_uri = None
    if state and state in oauth_states:
        redirect_uri = oauth_states[state].get("redirect_uri")
        oauth_states.pop(state, None)  # Remove used state
    
    # Process OAuth callback with matching redirect_uri
    result = await user_service.google_oauth_callback(code, redirect_uri=redirect_uri)
    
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
    
    Note: redirect_uri should be included in the request body if using custom redirect.
    """
    # Use redirect_uri from request if provided
    redirect_uri = getattr(token_request, 'redirect_uri', None)
    
    result = await user_service.google_oauth_callback(
        token_request.code,
        redirect_uri=redirect_uri
    )
    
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
            redirect_uri=redirect_uri
        )
        
        return {
            "auth_url": auth_url,
            "state": state
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
