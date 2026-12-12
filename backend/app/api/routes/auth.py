from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas import DemoLoginRequest, GoogleLoginRequest, ProfileUpdateRequest
from app.serializers import user_dict
from app.services.google_auth import GoogleAuthError, verify_google_id_token

logger = logging.getLogger("sahaara.auth")

router = APIRouter(tags=["auth"])


def _persona_description(user: User) -> str:
    if user.role == "senior":
        return "Lakshmi Devi — 68, preparing a reimbursement claim after a hospital stay."
    return "Ananya Rao — Lakshmi's daughter, helping with documents."


@router.get("/auth/demo-users")
def demo_users(db: Session = Depends(get_db)) -> dict:
    """Public list of seeded demo personas for the login screen."""
    users = list(db.scalars(select(User).where(User.is_demo.is_(True)).order_by(User.role)))
    return {
        "users": [
            {**user_dict(user), "description": _persona_description(user)} for user in users
        ]
    }


@router.post("/auth/demo-login")
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)) -> dict:
    user: User | None = None
    if payload.user_id:
        user = db.get(User, payload.user_id)
    elif payload.email:
        user = db.scalar(select(User).where(User.email == str(payload.email)))
    else:
        user = db.scalar(
            select(User).where(User.role == payload.role, User.is_demo.is_(True)).order_by(User.created_at)
        )
    if not user:
        raise HTTPException(status_code=404, detail="No demo account for that role. Reset the demo first.")
    if user.role != payload.role and not payload.user_id:
        raise HTTPException(status_code=400, detail="That account has a different role.")
    if payload.language:
        user.language = payload.language
        db.commit()
    token, expires_at = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "expires_at": expires_at, "user": user_dict(user)}


@router.get("/auth/providers")
def auth_providers() -> dict:
    """Which real sign-in providers this deployment can offer.

    The frontend reads this before loading Google Identity Services, so the
    Google button only appears when the server actually has a client id.
    """
    client_id = (settings.GOOGLE_CLIENT_ID or "").strip() or None
    return {
        "google": {
            "enabled": bool(client_id),
            "client_id": client_id,
        },
        "demo": {"enabled": True},
    }


@router.post("/auth/google")
def google_login(payload: GoogleLoginRequest, db: Session = Depends(get_db)) -> dict:
    """Sign in with a Google ID token, creating a ready-to-use demo claim on first use."""
    try:
        profile = verify_google_id_token(payload.credential)
    except GoogleAuthError as exc:
        raise HTTPException(
            status_code=503 if exc.unavailable else 401, detail=str(exc)
        ) from exc

    user = db.scalar(select(User).where(User.email == profile["email"]))
    created = False
    if not user:
        user = User(
            full_name=profile["full_name"],
            email=profile["email"],
            role="senior",
            language="en",
            is_demo=False,
            accessibility={"large_text": False, "high_contrast": False},
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created = True
        try:
            from app.scripts.seed import seed_personal_claim

            seed_personal_claim(db, user)
        except Exception:  # noqa: BLE001
            # The account still works; the senior can start a claim from onboarding.
            logger.exception("Could not prepare a starter claim for user %s", user.id)
            db.rollback()

    token, expires_at = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at,
        "user": user_dict(user),
        "provider": "google",
        "created": created,
    }


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return user_dict(user)


@router.patch("/auth/me")
def update_me(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.full_name:
        user.full_name = payload.full_name
    if payload.language:
        user.language = payload.language
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.accessibility is not None:
        user.accessibility = payload.accessibility
    db.commit()
    db.refresh(user)
    return user_dict(user)
