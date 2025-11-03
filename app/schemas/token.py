# app/schemas/token.py
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel


class Token(BaseModel):
    """
    OAuth2-style token response.
    token_type is a constant 'bearer' enforced by Literal.
    """
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: Optional[int] = None
    refresh_token: Optional[str] = None


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    iat: Optional[int] = None
    nbf: Optional[int] = None
    exp: Optional[int] = None
    jti: Optional[str] = None
    type: Optional[str] = None
    roles: Optional[list[str]] = None


class TokenRefreshRequest(BaseModel):
    refresh_token: str


class TokenIntrospectResponse(BaseModel):
    active: bool
    scope: Optional[str] = None
    client_id: Optional[str] = None
    username: Optional[str] = None
    token_type: Optional[str] = None
    exp: Optional[int] = None
    iat: Optional[int] = None
    nbf: Optional[int] = None
    sub: Optional[str] = None
    aud: Optional[str] = None
    iss: Optional[str] = None
    jti: Optional[str] = None
