from fastapi import APIRouter, Depends, HTTPException, Body, File, UploadFile, Form, Response
from fastapi.responses import RedirectResponse
from typing import  Dict
from pydantic import BaseModel
from app.services.user_service import UserService, get_user_service
from app.schemas.user import UserCreate, UserLogin, UserUpdate, User, PasswordChange, Token
from app.schemas.email_verification import EmailVerificationRequest, ResendVerificationRequest
from app.utils.file_utils import save_avatar_file, delete_avatar_file
from app.api.dependencies import get_current_user
from app.schemas.otp_verfication import OTPRequest, OTPVerificationRequest, ForgotPasswordOTPRequest, ResetPasswordOTPRequest

router = APIRouter()

@router.post("/register", response_model=Dict)
async def register_user(
    user_data: UserCreate,
    user_service: UserService = Depends(get_user_service)
):
    """
    Register a new user and send email verification.
    User account will be created only after email verification.
    """
    result = await user_service.register(
        username=user_data.username,
        email=user_data.email,
        password=user_data.password,
        full_name=user_data.full_name
    )
    
    if not result["success"]:
        if "already exists" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/login", response_model=Dict)
async def login_user(
    login_data: UserLogin,
    user_service: UserService = Depends(get_user_service)
):
    """
    Login a user.
    """
    print("1")
    result = await user_service.login_user(
        username=login_data.username,
        password=login_data.password
    )
    
    
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    
    return result

@router.post("/send-otp", response_model=Dict)
async def send_otp_email(
    otp_request: OTPRequest = Body(...),
    user_service: UserService = Depends(get_user_service)
):
    """
    Gửi mã OTP qua email để xác minh tài khoản.
    """
    result = await user_service.send_otp_email(email=otp_request.email)
    
    if not result["success"]:
        if "not found" in result.get("error", ""):
            raise HTTPException(status_code=404, detail=result["error"])
        if "already verified" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/verify-otp", response_model=Dict)
async def verify_otp_code(
    otp_verification: OTPVerificationRequest = Body(...),
    user_service: UserService = Depends(get_user_service)
):
    """
    Xác minh mã OTP để hoàn tất đăng ký tài khoản.
    """
    result = await user_service.verify_otp_code(
        email=otp_verification.email,
        otp_code=otp_verification.otp_code
    )
    
    if not result["success"]:
        if "invalid" in result.get("error", "") or "expired" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        if "not found" in result.get("error", ""):
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/forgot-password/send-otp", response_model=Dict)
async def send_forgot_password_otp(
    otp_request: ForgotPasswordOTPRequest = Body(...),
    user_service: UserService = Depends(get_user_service)
):
    """
    Gửi mã OTP qua email để reset mật khẩu.
    """
    result = await user_service.send_forgot_password_otp(email=otp_request.email)
    
    if not result["success"]:
        if "not found" in result.get("error", ""):
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post('/verify-otp-forgot-password', response_model=Dict)
async def verify_forgot_password_otp(
    otp_verification: OTPVerificationRequest = Body(...),
    user_service: UserService = Depends(get_user_service)
):
    """
    Xác minh mã OTP cho việc reset mật khẩu.
    """
    result = await user_service.verify_forgot_password_otp(
        email=otp_verification.email,
        otp_code=otp_verification.otp_code
    )
    
    if not result["success"]:
        if "invalid" in result.get("error", "") or "expired" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        if "not found" in result.get("error", ""):
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/reset-password", response_model=Dict)
async def reset_password_with_otp(
    reset_request: ResetPasswordOTPRequest = Body(...),
    user_service: UserService = Depends(get_user_service)
):
    """
    Xác minh mã OTP và reset mật khẩu.
    """
    result = await user_service.reset_password(
        email=reset_request.email,
        new_password=reset_request.new_password
    )
    
    if not result["success"]:
        if "invalid" in result.get("error", "") or "expired" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        if "not found" in result.get("error", ""):
            raise HTTPException(status_code=404, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result



@router.get("/me", response_model=Dict)
async def get_my_profile(
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Get current user profile.
    """
    user_id = current_user.get("user_id")
    result = await user_service.get_user_by_id(user_id=user_id)
    
    if not result["success"]:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result

@router.put("/me", response_model=Dict)
async def update_user_profile(
    user_data: UserUpdate = Body(...),
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Update user profile.
    
    Updates user's full name and email.
    """
    user_id = current_user.get("user_id")
    result = await user_service.update_user_profile(
        user_id=user_id,
        data={
            "full_name": user_data.full_name,
            "email": user_data.email
        }
    )
    
    if not result["success"]:
        if "already in use" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.put("/change-password", response_model=Dict)
async def change_password(
    password_data: PasswordChange = Body(...),
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Change user password.
    """
    user_id = current_user.get("user_id")
    result = await user_service.change_password(
        user_id=user_id,
        current_password=password_data.current_password,
        new_password=password_data.new_password
    )
    
    if not result["success"]:
        if "incorrect" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

class AvatarUpdate(BaseModel):
    """Schema for avatar update."""
    avatar_url: str

@router.put("/avatar", response_model=Dict)
async def update_avatar(
    avatar_data: AvatarUpdate = Body(...),
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Update user avatar with URL.
    """
    user_id = current_user.get("user_id")
    result = await user_service.update_avatar(
        user_id=user_id,
        avatar_url=avatar_data.avatar_url
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    return result

@router.post("/avatar/upload", response_model=Dict)
async def upload_avatar(
    file: UploadFile = File(..., description="Avatar image file"),
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Upload avatar image file.
    
    This endpoint allows uploading an image file to use as avatar.
    The file will be saved and a URL will be generated.
    """
    # Validate file type
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    
    # Save the uploaded file
    avatar_url = await save_avatar_file(file)
    if not avatar_url:
        raise HTTPException(status_code=500, detail="Failed to save avatar file")
    
    # Update user's avatar in database
    user_id = current_user.get("user_id")
    result = await user_service.update_avatar(
        user_id=user_id,
        avatar_url=avatar_url
    )
    
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["error"])
    
    # Delete old avatar file if exists
    old_avatar_url = result.get("old_avatar_url")
    if old_avatar_url and "/static/avatars/" in old_avatar_url:
        await delete_avatar_file(old_avatar_url)
    
    return result

@router.post("/logout", response_model=Dict)
async def logout_user(
    response: Response,
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Logout a user by invalidating their token.
    
    This endpoint will:
    1. Clear the authentication cookie if set
    2. Return a success response
    
    The actual token invalidation would typically happen client-side
    by removing the token from storage.
    """
    # Clear any HTTP-only cookies if you're using them
    response.delete_cookie(key="access_token")
    
    # Get user info for the response
    user_id = current_user.get("user_id")
    username = current_user.get("username", "User")
    
    return {
        "success": True,
        "message": f"User {username} has been logged out successfully",
        "user_id": user_id
    }

@router.post("/refresh-token", response_model=Dict)
async def refresh_token(
    current_user: dict = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Generate a new access token for the current user.
    
    This endpoint will:
    1. Verify the current user's token
    2. Generate a new token with updated expiration
    3. Return the new token
    """
    user_id = current_user.get("user_id")
    
    # Get fresh user data
    user_result = await user_service.get_user_by_id(user_id)
    
    if not user_result["success"]:
        raise HTTPException(status_code=401, detail="Could not refresh token")
    
    user_data = user_result["user"]
    
    # Create a new token
    token = user_service.create_access_token(data={
        "user_id": str(user_data["user_id"]),
        "username": user_data["username"],
        "role": user_data["role"]
    })
    
    return {
        "success": True,
        "new_access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user_data["user_id"],
            "username": user_data["username"],
            "role": user_data["role"]
        }
    }
