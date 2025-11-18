"""
User endpoints - protected routes requiring authentication.
"""
from fastapi import APIRouter, Depends
from app.models import User
from app.schemas.user import UserResponse
from app.api.deps import get_current_user

router = APIRouter()


@router.get("/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    """
    Get current authenticated user information.
    
    This is a protected endpoint that requires a valid JWT token.
    Returns the user's profile information.
    """
    return current_user
