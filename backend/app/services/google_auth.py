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
import time

import httpx

from app.core.config import settings

logger = logging.getLogger("sahaara.google")

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
VALID_GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleAuthError(Exception):
    """Raised when a Google credential cannot be trusted."""

    def __init__(self, message: str, *, unavailable: bool = False) -> None:
        super().__init__(message)
        self.unavailable = unavailable


def _client_id() -> str | None:
    value = (settings.GOOGLE_CLIENT_ID or "").strip()
    return value or None


def google_configured() -> bool:
    return bool(_client_id())


def verify_google_id_token(credential: str) -> dict:
    """Return the verified profile for a Google ID token, or raise GoogleAuthError."""
    client_id = _client_id()
    if not client_id:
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
        logger.warning("Google token verification failed: %s", type(exc).__name__)
        raise GoogleAuthError(
            "Google sign-in is temporarily unavailable. Please try again.",
            unavailable=True,
        ) from exc

    if response.status_code != 200:
        raise GoogleAuthError("Google could not verify this sign-in. Please try again.")

    try:
        data = response.json()
    except ValueError as exc:
        raise GoogleAuthError("Google could not verify this sign-in. Please try again.") from exc

    if not isinstance(data, dict):
        raise GoogleAuthError("Google could not verify this sign-in. Please try again.")

    if str(data.get("aud", "")) != client_id:
        raise GoogleAuthError("This Google sign-in was issued for a different application.")

    issuer = str(data.get("iss", "")).strip()
    if issuer not in VALID_GOOGLE_ISSUERS:
        raise GoogleAuthError("This Google sign-in was not issued by Google.")

    if str(data.get("email_verified", "")).lower() not in {"true", "1"}:
        raise GoogleAuthError("Your Google email address is not verified.")

    raw_exp = data.get("exp")
    try:
        exp_ts = int(float(str(raw_exp)))
    except (TypeError, ValueError) as exc:
        raise GoogleAuthError("This Google sign-in has an invalid expiry. Please try again.") from exc
    if exp_ts <= int(time.time()):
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
