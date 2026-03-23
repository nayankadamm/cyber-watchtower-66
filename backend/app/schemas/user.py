
"""
Pydantic schemas for User-related requests and responses.
"""
from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional


class UserBase(BaseModel):
    """Base User schema with common attributes."""
    email: EmailStr


class UserCreate(BaseModel):
    """Schema for user registration request."""
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema for user response (without password)."""
    id: int
    email: str
    full_name: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True  # Enables ORM mode for SQLAlchemy models


class UserUpdate(BaseModel):
    """Schema for user profile update."""
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None


class UserInDB(UserBase):
    """Schema for user in database (includes hashed password)."""
    id: int
    hashed_password: str
    created_at: datetime
    
    class Config:
        from_attributes = True
