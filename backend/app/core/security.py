"""Signed application session tokens backed by revocable UserSession records."""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import time

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import User, UserSession, new_id, utcnow


class TokenError(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64decode(raw: str) -> bytes:
    padding = "=" * (-len(raw) % 4)
    return base64.urlsafe_b64decode(raw + padding)


def create_access_token(
    user: User, db: Session | None = None, provider: str | None = None
) -> tuple[str, int]:
    now = int(time.time())
    expires_at = now + settings.ACCESS_TOKEN_TTL_MINUTES * 60
    jti = new_id()
    if db is not None:
        session_row = UserSession(
            id=jti,
            user_id=user.id,
            provider=provider or user.auth_provider or "demo",
            expires_at=datetime.fromtimestamp(expires_at, tz=timezone.utc),
        )
        db.add(session_row)
        db.commit()

    payload = {
        "jti": jti,
        "sub": user.id,
        "role": user.role,
        "iat": now,
        "exp": expires_at,
    }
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
    if not payload.get("sub"):
        raise TokenError("Invalid token subject")
    return payload


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to continue",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return authorization.split(" ", 1)[1].strip()


def get_current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    token = _extract_bearer(authorization)
    try:
        payload = decode_token(token)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    session_row = db.get(UserSession, jti)
    if not session_row or session_row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or signed out",
            headers={"WWW-Authenticate": "Bearer"},
        )
    expires_at = session_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < utcnow() - timedelta(seconds=5):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, payload.get("sub"))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unknown session",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def revoke_session_token(token: str, db: Session) -> bool:
    try:
        payload = decode_token(token)
    except TokenError:
        return False
    jti = payload.get("jti")
    if not jti:
        return False
    session_row = db.get(UserSession, jti)
    if session_row and session_row.revoked_at is None:
        session_row.revoked_at = utcnow()
        db.commit()
        return True
    return False


def get_optional_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User | None:
    if not authorization:
        return None
    try:
        return get_current_user(authorization=authorization, db=db)
    except HTTPException:
        return None
