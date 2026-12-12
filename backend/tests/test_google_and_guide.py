"""Google sign-in wiring and the public guided-demo page."""
from __future__ import annotations

import time
from types import SimpleNamespace

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Claim, User
from app.scripts.seed import seed_personal_claim
from app.services import google_auth


def test_auth_providers_reports_google_state(client):
    body = client.get("/api/auth/providers").json()
    assert body["demo"]["enabled"] is True
    # The test environment has no GOOGLE_CLIENT_ID, so the button stays off.
    assert body["google"]["enabled"] is False
    assert body["google"]["client_id"] is None


def test_google_login_without_configuration_is_labelled(client):
    response = client.post(
        "/api/auth/google", json={"credential": "x" * 40}
    )
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()


def test_demo_guide_lists_the_prefilled_case(client):
    body = client.get("/api/demo/guide").json()
    assert {persona["role"] for persona in body["personas"]} == {"senior", "caregiver"}
    assert body["claim"]["reference"]
    assert len(body["documents"]) >= 5
    assert any(document["is_unreadable"] for document in body["documents"])
    assert len(body["policy_clauses"]) >= 5
    assert len(body["walkthrough"]) == 8
    assert body["sample_questions"]
    assert body["prefilled"]["hospital"] == "Sunrise Multispeciality Hospital"


def test_seed_personal_claim_gives_a_new_user_a_usable_case(client):
    with SessionLocal() as db:
        user = User(
            full_name="Test Sign In",
            email="google.tester@example.com",
            role="senior",
            language="en",
            is_demo=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        try:
            claim = seed_personal_claim(db, user)
            db.refresh(claim)
            assert claim.reference.startswith("SAH-")
            assert len(claim.documents) == 7
            assert claim.policy_clauses
            assert claim.stage >= 1
            assert any(document.quality == "unreadable" for document in claim.documents)
        finally:
            created = db.scalar(select(Claim).where(Claim.senior_id == user.id))
            if created:
                db.delete(created)
                db.commit()
            db.delete(user)
            db.commit()
            assert db.scalar(select(Claim).where(Claim.senior_id == user.id)) is None


def _mock_tokeninfo(monkeypatch, payload: dict, status_code: int = 200):
    def fake_get(url, params=None, timeout=15.0):  # noqa: ARG001
        return SimpleNamespace(status_code=status_code, json=lambda: payload)

    monkeypatch.setattr(google_auth.httpx, "get", fake_get)


def _valid_claims(**overrides) -> dict:
    base = {
        "aud": "test-google-client-id.apps.googleusercontent.com",
        "iss": "https://accounts.google.com",
        "email": "meera.iyer@example.com",
        "email_verified": "true",
        "name": "Meera Iyer",
        "exp": str(int(time.time()) + 3600),
    }
    base.update(overrides)
    return base


def test_auth_providers_enabled_when_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    body = client.get("/api/auth/providers").json()
    assert body["google"]["enabled"] is True
    assert body["google"]["client_id"] == "test-google-client-id.apps.googleusercontent.com"


def test_google_login_success_creates_senior_user_and_reuses_account(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, _valid_claims())

    first = client.post("/api/auth/google", json={"credential": "valid-id-token-" + "x" * 30})
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["provider"] == "google"
    assert first_body["created"] is True
    assert first_body["user"]["email"] == "meera.iyer@example.com"
    assert first_body["user"]["role"] == "senior"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {first_body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "meera.iyer@example.com"

    second = client.post("/api/auth/google", json={"credential": "valid-id-token-" + "y" * 30})
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "meera.iyer@example.com"))
        if user:
            for claim in list(db.scalars(select(Claim).where(Claim.senior_id == user.id))):
                db.delete(claim)
            db.commit()
            db.delete(user)
            db.commit()


def test_google_login_rejects_expired_token(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, _valid_claims(exp=str(int(time.time()) - 60)))

    response = client.post("/api/auth/google", json={"credential": "expired-token-" + "x" * 30})
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_google_login_rejects_wrong_audience(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, _valid_claims(aud="other-client-id.apps.googleusercontent.com"))

    response = client.post("/api/auth/google", json={"credential": "wrong-aud-token-" + "x" * 30})
    assert response.status_code == 401
    assert "different application" in response.json()["detail"].lower()


def test_google_login_rejects_wrong_issuer(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, _valid_claims(iss="https://evil.example.com"))

    response = client.post("/api/auth/google", json={"credential": "wrong-iss-token-" + "x" * 30})
    assert response.status_code == 401
    assert "not issued by google" in response.json()["detail"].lower()


def test_google_login_rejects_unverified_email(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, _valid_claims(email_verified="false"))

    response = client.post("/api/auth/google", json={"credential": "unverified-token-" + "x" * 30})
    assert response.status_code == 401
    assert "not verified" in response.json()["detail"].lower()


def test_google_login_rejects_invalid_token_status(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    _mock_tokeninfo(monkeypatch, {"error_description": "Invalid Value"}, status_code=400)

    response = client.post("/api/auth/google", json={"credential": "invalid-token-" + "x" * 30})
    assert response.status_code == 401


def test_google_login_handles_network_outage(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")

    def fail_get(url, params=None, timeout=15.0):  # noqa: ARG001
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(google_auth.httpx, "get", fail_get)

    response = client.post("/api/auth/google", json={"credential": "outage-token-" + "x" * 30})
    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"].lower()
