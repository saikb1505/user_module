# app/services/user_service.py
from sqlalchemy.orm import Session
from typing import Optional, List

from app.db.models.user import User, RoleEnum
from app.schemas.user import UserCreate, UserUpdate
from app.core.security import hash_password


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """
    Retrieve a user from the database by email.
    Returns None if the user doesn't exist.
    """
    return db.query(User).filter(User.email == email).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    """
    Retrieve a user by their primary key (id).
    """
    return db.query(User).filter(User.id == user_id).first()


def get_users(db: Session, skip: int = 0, limit: int = 100) -> List[User]:
    """
    Retrieve a paginated list of users.
    Used in admin routes or dashboard listing.
    """
    return db.query(User).offset(skip).limit(limit).all()

def create_user(db: Session, user_in: UserCreate, role: RoleEnum = RoleEnum.user) -> User:
    """
    Create a new user in the database.
    - Hashes the password before saving.
    - Sets default role to 'user' unless otherwise provided.
    """
    user = User(
        email=user_in.email.lower(),
        hashed_password=hash_password(user_in.password),
        full_name=user_in.full_name,
        role=role,
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: User, updates: UserUpdate) -> User:
    """
    Update user details.
    - Hashes password if it’s being changed.
    - Applies partial updates (only fields present in the request).
    """
    update_data = updates.dict(exclude_unset=True)
    if "password" in update_data:
        update_data["hash_password"] = hash_password(update_data.pop("password"))

    for field, value in update_data.items():
        setattr(user, field, value)

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user: User) -> None:
    """
    Permanently delete a user from the database.
    In production, consider using soft delete instead.
    """
    db.delete(user)
    db.commit()
