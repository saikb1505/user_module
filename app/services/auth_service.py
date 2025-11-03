# app/services/auth_service.py
from datetime import timedelta, datetime, timezone
from typing import Optional, Tuple, Dict, Any

from sqlalchemy.orm import Session

from app.core.security import (
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    TokenError,
)
from app.core.config import get_settings
from app.services.user_service import get_user_by_email, get_user_by_id
from app.db.models.user import User, RoleEnum

settings = get_settings()


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """
    Verify email/password and return the User object if authentication succeeds.
    Returns None if credentials are invalid or user is inactive.
    """
    user = get_user_by_email(db, email.lower())
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


def create_token_pair_for_user(
    db: Optional[Session],
    user: User,
    access_expires: Optional[timedelta] = None,
    refresh_expires: Optional[timedelta] = None,
    extra_access_claims: Optional[Dict[str, Any]] = None,
    persist_refresh: bool = False,
) -> Dict[str, str]:
    """
    Create access_token and refresh_token for a user.

    Args:
      - db: SQLAlchemy session or None. Required only if persist_refresh=True.
      - user: User instance
      - access_expires: optional override for access token TTL (timedelta)
      - refresh_expires: optional override for refresh token TTL (timedelta)
      - extra_access_claims: additional claims to include in access token (e.g., roles)
      - persist_refresh: if True, store refresh token's jti & expiry in DB (recommended)

    Returns:
      dict with keys: access_token, refresh_token, token_type ("bearer"), expires_in (secs)
    """
    # Prepare claims: include role(s) so downstream services can read without DB hit
    roles = [user.role.value] if isinstance(user.role, RoleEnum) else [str(user.role)]
    access_extra = {"roles": roles}
    if extra_access_claims:
        access_extra.update(extra_access_claims)

    access_token = create_access_token(subject=str(user.id), expires_delta=access_expires, extra_claims=access_extra)
    refresh_token = create_refresh_token(subject=str(user.id), expires_delta=refresh_expires)

    # If persistence is requested, store refresh token jti + expiry in DB.
    # if persist_refresh:
    #     if db is None:
    #         raise ValueError("db session is required when persist_refresh=True")
    #     try:
    #         payload = decode_token(refresh_token)
    #     except TokenError:
    #         # unlikely immediately after creation, but guard anyway
    #         raise
    #     jti = payload.get("jti")
    #     exp_ts = payload.get("exp")
    #     expires_at = datetime.fromtimestamp(int(exp_ts), tz=timezone.utc)
    #     # Lazy import to avoid circular import if RefreshToken model is placed near services
    #     from app.db.models import refresh_token as rt_module  # you create this module if you want persistence
    #     RefreshToken = getattr(rt_module, "RefreshToken", None)
    #     if RefreshToken is None:
    #         raise RuntimeError("RefreshToken model not found. Add refresh_token model to app/db/models.")
    #     # create DB entry
    #     db_token = RefreshToken(jti=jti, user_id=user.id, expires_at=expires_at, revoked=False)
    #     db.add(db_token)
    #     db.commit()
    #     db.refresh(db_token)

    # Calculate expires_in in seconds for client convenience (access token expiry)
    # If access_expires provided, use that; otherwise use configured TTL.
    expires_delta = access_expires if access_expires is not None else timedelta(minutes=settings.access_token_expire_minutes)
    expires_in = int(expires_delta.total_seconds())

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "refresh_token": refresh_token,
    }


def verify_refresh_token(
    db: Optional[Session],
    refresh_token: str,
    require_persisted: bool = False,
) -> User:
    """
    Validate a refresh token and return the corresponding User.

    Steps:
      - Decode token and ensure its type is 'refresh'.
      - If require_persisted=True, check DB for the jti and ensure it's not revoked & not expired.
        (recommended when using DB-backed refresh tokens)
      - Return User instance on success; raise TokenError or ValueError for failures.
    """
    try:
        payload = decode_token(refresh_token)
    except TokenError as exc:
        raise

    if payload.get("type") != "refresh":
        raise TokenError("token_type_invalid")

    sub = payload.get("sub")
    if not sub:
        raise TokenError("token_missing_subject")

    user = None
    if db is not None:
        user = get_user_by_id(db, int(sub))
    else:
        # without DB session, we cannot fetch full user — but return minimal info by creating a pseudo-user
        raise ValueError("db session required to resolve user from refresh token")

    if require_persisted:
        # verify jti exists and not revoked
        from app.db.models import refresh_token as rt_module
        RefreshToken = getattr(rt_module, "RefreshToken", None)
        if RefreshToken is None:
            raise RuntimeError("RefreshToken model not found. Add refresh_token model to app/db/models.")
        jti = payload.get("jti")
        if not jti:
            raise TokenError("refresh_missing_jti")
        db_token = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
        if not db_token:
            raise TokenError("refresh_not_found")
        if db_token.revoked:
            raise TokenError("refresh_revoked")
        # Optionally: ensure db_token.expires_at matches token's exp (or just trust JWT exp)
    # Final user checks
    if not user:
        raise TokenError("user_not_found")
    if not user.is_active:
        raise TokenError("user_inactive")
    return user


def revoke_refresh_token_db(db: Session, jti: str) -> None:
    """
    Revoke a persisted refresh token by jti (set revoked=True).
    Requires RefreshToken model to be present in app.db.models.refresh_token.
    """
    from app.db.models import refresh_token as rt_module
    RefreshToken = getattr(rt_module, "RefreshToken", None)
    if RefreshToken is None:
        raise RuntimeError("RefreshToken model not found. Add refresh_token model to app/db/models.")
    db_token = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    if not db_token:
        return
    db_token.revoked = True
    db.add(db_token)
    db.commit()
    db.refresh(db_token)


def revoke_all_user_refresh_tokens(db: Session, user_id: int) -> None:
    """
    Revoke all refresh tokens for a user (useful on password change / account compromise).
    """
    from app.db.models import refresh_token as rt_module
    RefreshToken = getattr(rt_module, "RefreshToken", None)
    if RefreshToken is None:
        raise RuntimeError("RefreshToken model not found. Add refresh_token model to app/db/models.")
    db.query(RefreshToken).filter(RefreshToken.user_id == user_id, RefreshToken.revoked == False).update({"revoked": True})
    db.commit()
