"""Signed demo session tokens.

The hackathon build uses HMAC-signed bearer tokens instead of an external
identity provider. The transport and verification mirror a JWT closely enough
that swapping in a real IdP is a contained change, and no third-party secret is
needed to run the demo.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import User


class TokenError(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(raw: str) -> bytes:
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def create_access_token(user: User) -> tuple[str, int]:
    expires_at = int(time.time()) + settings.ACCESS_TOKEN_TTL_MINUTES * 60
    payload = {"sub": user.id, "role": user.role, "exp": expires_at}
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = _b64encode(
        hmac.new(settings.SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest()
    )
    return f"{body}.{signature}", expires_at


def decode_token(token: str) -> dict:
    try:
        body, signature = token.split(".")
    except ValueError as exc:
        raise TokenError("Malformed token") from exc
    expected = _b64encode(
        hmac.new(settings.SECRET_KEY.encode(), body.encode(), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(signature, expected):
        raise TokenError("Invalid token signature")
    try:
        payload = json.loads(_b64decode(body))
    except (ValueError, json.JSONDecodeError) as exc:
        raise TokenError("Invalid token payload") from exc
    if int(payload.get("exp", 0)) < int(time.time()):
        raise TokenError("Token expired")
    return payload


def get_current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
        ) from exc
    user = db.get(User, payload.get("sub"))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown session")
    return user


def get_optional_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User | None:
    if not authorization:
        return None
    try:
        return get_current_user(authorization=authorization, db=db)
    except HTTPException:
        return None
