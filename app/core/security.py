# app/core/security.py
from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone
import uuid

import jwt  # PyJWT
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()

# Password hashing context (bcrypt)
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

#
# Password helpers
#
def hash_password(password: str) -> str:
    """
    Hash a plaintext password using passlib (bcrypt).
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plaintext password against a stored hash.
    Returns True when password matches.
    """
    return pwd_context.verify(plain_password, hashed_password)


#
# JWT helpers
#
class TokenError(Exception):
    """Generic token error for callers to catch (wraps PyJWT exceptions)."""


def _now_utc() -> datetime:
    """Return current UTC time with timezone info."""
    return datetime.now(timezone.utc)


def _generate_jti() -> str:
    """Generate a unique JWT ID (jti). Useful for revocation tracking."""
    return str(uuid.uuid4())


def create_access_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Create a JWT access token.

    - `subject` should be a unique identifier for the principal (e.g., user ID).
    - `expires_delta` optionally overrides default expiry (settings.access_token_expire_minutes).
    - `extra_claims` can hold custom claims like roles, scopes, etc.
    """
    now = _now_utc()
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    exp = now + expires_delta

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": _generate_jti(),
        "type": "access",
    }

    if extra_claims:
        payload.update(extra_claims)

    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    if isinstance(token, bytes):
        token = token.decode("utf-8")
    return token


def create_refresh_token(
    subject: str,
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Create a refresh token. By default, refresh tokens should have a longer expiry
    and are typically stored server-side (DB or revocation list) for revocation.
    """
    now = _now_utc()
    # default refresh expiry: 7 days (example). You can change this.
    if expires_delta is None:
        expires_delta = timedelta(days=7)
    exp = now + expires_delta

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": _generate_jti(),
        "type": "refresh",
    }

    if extra_claims:
        payload.update(extra_claims)

    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    if isinstance(token, bytes):
        token = token.decode("utf-8")
    return token


def decode_token(token: str) -> Dict[str, Any]:
    """
    Decode a JWT and return the payload as a dict.
    Raises TokenError on invalid/expired token.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "iat", "nbf", "sub"]},
        )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("token_expired") from exc
    except jwt.InvalidTokenError as exc:
        # catches DecodeError, InvalidSignatureError, InvalidAudienceError, etc.
        raise TokenError("token_invalid") from exc


#
# Convenience helpers
#
def get_token_subject(token: str) -> str:
    """
    Decode token and return the 'sub' (subject) claim, typically the user id.
    Raises TokenError on problems.
    """
    payload = decode_token(token)
    sub = payload.get("sub")
    if not sub:
        raise TokenError("token_missing_subject")
    return str(sub)


def token_is_type(token: str, expected_type: str) -> bool:
    """
    Helper to check token type claim (e.g., 'access' or 'refresh').
    """
    payload = decode_token(token)
    return payload.get("type") == expected_type
