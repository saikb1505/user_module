# app/api/v1/auth_routes.py
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.user import UserCreate, UserResponse
from app.schemas.token import Token, TokenRefreshRequest
from app.services.user_service import get_user_by_email, create_user
from app.services.auth_service import (
    authenticate_user,
    create_token_pair_for_user,
    verify_refresh_token,
    revoke_refresh_token_db,
)
from app.api.deps import get_current_active_user
from app.db.models.user import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


# -----------------------------------------------------------------------------
# Register new user
# -----------------------------------------------------------------------------
@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user_in: UserCreate, db: Session = Depends(get_db)):
    """
    Register a new user account.
    - Checks if email already exists.
    - Hashes password and stores securely.
    - Returns the newly created user (without password).
    """
    existing_user = get_user_by_email(db, user_in.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = create_user(db, user_in)
    return user


# -----------------------------------------------------------------------------
# Login endpoint (issue access + refresh tokens)
# -----------------------------------------------------------------------------
@router.post("/token", response_model=Token)
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """
    Authenticate user with email & password.
    Returns access_token and refresh_token pair.
    """
    # import pdb; pdb.set_trace()
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    tokens = create_token_pair_for_user(db=db, user=user, persist_refresh=True)
    return tokens


# -----------------------------------------------------------------------------
# Refresh access token
# -----------------------------------------------------------------------------
@router.post("/refresh", response_model=Token)
def refresh_access_token(req: TokenRefreshRequest, db: Session = Depends(get_db)):
    """
    Exchange a valid refresh token for a new access token (and optionally new refresh token).
    Implements token rotation by revoking the old refresh token.
    """
    try:
        user = verify_refresh_token(db=db, refresh_token=req.refresh_token, require_persisted=True)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=str(exc))

    # decode to get old jti and revoke it before rotation
    from app.core.security import decode_token
    payload = decode_token(req.refresh_token)
    old_jti = payload.get("jti")
    if old_jti:
        revoke_refresh_token_db(db, old_jti)

    new_tokens = create_token_pair_for_user(db=db, user=user, persist_refresh=True)
    return new_tokens


# -----------------------------------------------------------------------------
# Get current logged-in user
# -----------------------------------------------------------------------------
@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_active_user)):
    """
    Returns current authenticated user's details.
    Requires a valid access token.
    """
    return current_user


# -----------------------------------------------------------------------------
# Optional: Logout (revoke current refresh token)
# -----------------------------------------------------------------------------
@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_user(req: TokenRefreshRequest, db: Session = Depends(get_db)):
    """
    Log out the user by revoking the provided refresh token.
    """
    from app.core.security import decode_token
    try:
        payload = decode_token(req.refresh_token)
        jti = payload.get("jti")
        if jti:
            revoke_refresh_token_db(db, jti)
    except Exception:
        pass  # intentionally silent — token may already be expired
    return
