# app/schemas/user.py
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from enum import Enum


class Role(str, Enum):
    """Represents user roles in the system (matches RoleEnum in DB)."""
    user = "user"
    admin = "admin"
    manager = "manager"


class UserBase(BaseModel):
    """Common fields shared between multiple user schemas."""
    email: EmailStr = Field(..., example="user@example.com")
    full_name: Optional[str] = Field(None, example="John Doe")
    is_active: Optional[bool] = True
    role: Optional[Role] = Role.user


class UserCreate(BaseModel):
    """Schema for user registration (input)."""
    email: EmailStr = Field(..., example="newuser@example.com")
    password: str = Field(..., min_length=6, example="StrongPass123")
    full_name: Optional[str] = Field(None, example="New User")


class UserUpdate(BaseModel):
    """Schema for updating user information (input)."""
    full_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=6)
    role: Optional[Role] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """Schema for returning user details (output)."""
    id: int
    email: EmailStr
    full_name: Optional[str]
    is_active: bool
    role: Role

    class Config:
        orm_mode = True
        from_attributes = True  # SQLAlchemy 2.0 compatible


class UserListResponse(BaseModel):
    """Schema for returning multiple users (output)."""
    users: list[UserResponse]
    total: int
