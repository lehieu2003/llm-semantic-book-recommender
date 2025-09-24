from fastapi import APIRouter, Depends, HTTPException, Body, Path, Query
from typing import List, Dict, Optional
from uuid import UUID

from app.services.user_service import UserService, get_user_service
from app.schemas.user import UserCreate, UserUpdate, User
from app.api.dependencies import get_admin_user

router = APIRouter()

@router.get("/users", response_model=Dict)
async def get_all_users(
    page: int = Query(1, description="Page number"),
    limit: int = Query(20, description="Items per page"),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Get all users (admin only).
    """
    offset = (page - 1) * limit
    result = await user_service.get_all_users(limit=limit, offset=offset)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to retrieve users"))
    
    return result

@router.put("/users/{user_id}/role", response_model=Dict)
async def update_user_role(
    user_id: UUID = Path(..., description="User ID"),
    role_data: dict = Body(..., example={"role": "admin"}),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Update user role (admin only).
    """
    new_role = role_data.get("role")
    
    if new_role not in ["user", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role specified")
    
    result = await user_service.update_user_role(str(user_id), new_role)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to update user role"))
    
    return result

@router.post("/users", response_model=Dict)
async def create_user(
    user_data: UserCreate = Body(...),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Create a new user (admin only).
    """
    result = await user_service.admin_create_user(
        username=user_data.username,
        email=user_data.email,
        password=user_data.password,
        full_name=user_data.full_name,
        role=user_data.role if hasattr(user_data, "role") else "user"
    )
    
    if not result.get("success"):
        if "already exists" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to create user"))
    
    return result

@router.get("/users/{user_id}", response_model=Dict)
async def get_user_by_id(
    user_id: UUID = Path(..., description="User ID"),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Get user details by ID (admin only).
    """
    result = await user_service.admin_get_user_by_id(str(user_id))
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "User not found"))
    
    return result

@router.put("/users/{user_id}", response_model=Dict)
async def update_user(
    user_id: UUID = Path(..., description="User ID"),
    user_data: UserUpdate = Body(...),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Update user information (admin only).
    """
    update_data = {
        "username": user_data.username,
        "email": user_data.email,
        "full_name": user_data.full_name,
        "role": user_data.role if hasattr(user_data, "role") else None
    }
    
    # Remove None values
    update_data = {k: v for k, v in update_data.items() if v is not None}
    
    result = await user_service.admin_update_user(str(user_id), **update_data)
    
    if not result.get("success"):
        if "already in use" in result.get("error", ""):
            raise HTTPException(status_code=400, detail=result["error"])
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to update user"))
    
    return result

@router.delete("/users/{user_id}", response_model=Dict)
async def delete_user(
    user_id: UUID = Path(..., description="User ID"),
    soft_delete: bool = Query(True, description="If true, soft delete (deactivate) the user instead of hard delete"),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Delete or deactivate user (admin only).
    """
    result = await user_service.admin_delete_user(str(user_id), soft_delete=soft_delete)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to delete user"))
    
    return result

@router.post("/users/{user_id}/toggle-status", response_model=Dict)
async def toggle_user_status(
    user_id: UUID = Path(..., description="User ID"),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Toggle user active status (admin only).
    """
    result = await user_service.admin_toggle_user_status(str(user_id))
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to toggle user status"))
    
    return result

@router.post("/users/{user_id}/reset-password", response_model=Dict)
async def reset_user_password(
    user_id: UUID = Path(..., description="User ID"),
    password_data: dict = Body(..., example={"new_password": "optional_new_password"}),
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Reset user password (admin only).
    """
    new_password = password_data.get("new_password")  # Optional
    
    result = await user_service.admin_reset_user_password(str(user_id), new_password=new_password)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to reset password"))
    
    return result

@router.get("/stats", response_model=Dict)
async def get_admin_stats(
    admin_user: dict = Depends(get_admin_user),
    user_service: UserService = Depends(get_user_service)
):
    """
    Get system statistics (admin only).
    """
    result = await user_service.get_admin_stats()
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Failed to get admin statistics"))
    
    return result
