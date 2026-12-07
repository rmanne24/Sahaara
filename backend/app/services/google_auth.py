"""Google Identity Services sign-in.

The browser receives a signed ID token from Google and posts it here. The token
is verified against Google's public tokeninfo endpoint, and its audience must
match this deployment's client id. Only the public client id is needed on the
server; there is no client secret because the flow is a browser ID-token flow.

When GOOGLE_CLIENT_ID is empty the endpoint reports that Google sign-in is not
configured instead of pretending to verify anything.
"""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger("sahaara.google")

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"


class GoogleAuthError(Exception):
    """Raised when a Google credential cannot be trusted."""

    def __init__(self, message: str, *, unavailable: bool = False) -> None:
        super().__init__(message)
        self.unavailable = unavailable


def google_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID)


def verify_google_id_token(credential: str) -> dict:
    """Return the verified profile for a Google ID token, or raise GoogleAuthError."""
    if not google_configured():
        raise GoogleAuthError(
            "Google sign-in is not configured on this server.", unavailable=True
        )
    if not credential or len(credential.strip()) < 20:
        raise GoogleAuthError("Google did not return a usable sign-in token.")

    try:
        response = httpx.get(
            GOOGLE_TOKENINFO_URL,
            params={"id_token": credential.strip()},
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("Google token verification failed: %s", exc)
        raise GoogleAuthError(
            "Google sign-in is temporarily unavailable. Please try again.",
            unavailable=True,
        ) from exc

    if response.status_code != 200:
        raise GoogleAuthError("Google could not verify this sign-in. Please try again.")

    data = response.json()
    if str(data.get("aud", "")) != settings.GOOGLE_CLIENT_ID:
        raise GoogleAuthError("This Google sign-in was issued for a different application.")
    if str(data.get("email_verified", "")).lower() not in {"true", "1"}:
        raise GoogleAuthError("Your Google email address is not verified.")
    if str(data.get("exp", "0")).isdigit() and int(data["exp"]) < 0:
        raise GoogleAuthError("This Google sign-in has expired. Please try again.")

    email = (data.get("email") or "").strip().lower()
    if "@" not in email:
        raise GoogleAuthError("Google did not share an email address.")

    name = (data.get("name") or "").strip() or email.split("@")[0].replace(".", " ").title()
    return {
        "email": email,
        "full_name": name[:120],
        "picture": data.get("picture"),
    }
