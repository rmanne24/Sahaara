"""Google Identity Services sign-in.

The browser receives a signed ID token from Google Identity Services and posts
it here. The token's cryptographic signature, issuer, audience, and expiry are
verified locally against Google's public JWKS certificates using `google-auth`.
"""
from __future__ import annotations

import logging

from google.auth.exceptions import GoogleAuthError as GoogleLibError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.core.config import settings

logger = logging.getLogger("sahaara.google")

VALID_GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})


class GoogleAuthError(Exception):
    """Raised when a Google credential cannot be trusted."""

    def __init__(self, message: str, *, unavailable: bool = False) -> None:
        super().__init__(message)
        self.unavailable = unavailable


def google_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_ID.strip())


def verify_google_id_token(credential: str) -> dict:
    """Return the verified profile for a Google ID token, or raise GoogleAuthError."""
    if not google_configured():
        raise GoogleAuthError(
            "Google sign-in is not configured on this server.", unavailable=True
        )
    cleaned = (credential or "").strip()
    if len(cleaned) < 20:
        raise GoogleAuthError("Google did not return a usable sign-in token.")

    client_id = settings.GOOGLE_CLIENT_ID.strip()  # type: ignore[union-attr]
    try:
        data = google_id_token.verify_oauth2_token(
            cleaned,
            google_requests.Request(),
            audience=client_id,
        )
    except ValueError as exc:
        msg = str(exc).lower()
        logger.warning("Google ID token rejected: %s", exc)
        if "expired" in msg:
            raise GoogleAuthError(
                "This Google sign-in has expired. Please try again."
            ) from exc
        if "audience" in msg or "wrong recipient" in msg:
            raise GoogleAuthError(
                "This Google sign-in was issued for a different application."
            ) from exc
        raise GoogleAuthError(
            "Google could not verify this sign-in. Please try again."
        ) from exc
    except GoogleLibError as exc:
        logger.warning("Google certificate fetch / verification error: %s", exc)
        raise GoogleAuthError(
            "Google sign-in is temporarily unavailable. Please try again.",
            unavailable=True,
        ) from exc

    issuer = str(data.get("iss") or "").strip()
    if issuer not in VALID_GOOGLE_ISSUERS:
        raise GoogleAuthError("This Google sign-in has an untrusted issuer.")

    if str(data.get("aud") or "") != client_id:
        raise GoogleAuthError("This Google sign-in was issued for a different application.")

    email_verified = data.get("email_verified")
    if str(email_verified).lower() not in {"true", "1"}:
        raise GoogleAuthError("Your Google email address is not verified.")

    sub = str(data.get("sub") or "").strip()
    if not sub:
        raise GoogleAuthError("Google did not share a valid account identifier.")

    email = (data.get("email") or "").strip().lower()
    if "@" not in email:
        raise GoogleAuthError("Google did not share an email address.")

    name = (data.get("name") or "").strip() or email.split("@")[0].replace(".", " ").title()
    return {
        "sub": sub,
        "email": email,
        "full_name": name[:120],
        "picture": data.get("picture"),
    }
