"""Google sign-in, session revocation, Vercel entrypoint, and guided-demo tests."""
from __future__ import annotations

from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Claim, User
from app.scripts.seed import seed_personal_claim


def test_auth_providers_reports_google_state(client):
    body = client.get("/api/auth/providers").json()
    assert body["demo"]["enabled"] is True
    assert body["google"]["enabled"] is False
    assert body["google"]["client_id"] is None


def test_google_login_without_configuration_is_labelled(client):
    response = client.post(
        "/api/auth/google", json={"credential": "x" * 40}
    )
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()


def test_google_login_end_to_end_and_logout(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    claims_payload = {
        "iss": "https://accounts.google.com",
        "aud": "test-google-client-id.apps.googleusercontent.com",
        "sub": "google-sub-1234567890",
        "email": "e2e.senior@gmail.com",
        "email_verified": True,
        "name": "Radha Krishna",
    }

    with patch("app.services.google_auth.google_id_token.verify_oauth2_token", return_value=claims_payload):
        res = client.post("/api/auth/google", json={"credential": "header.payload.signature"})
    assert res.status_code == 200
    body = res.json()
    assert body["provider"] == "google"
    assert body["created"] is True
    assert body["user"]["email"] == "e2e.senior@gmail.com"
    assert body["user"]["is_demo"] is False
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Token works on /api/auth/me
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "e2e.senior@gmail.com"

    # Second login reuses existing account without creating a duplicate
    with patch("app.services.google_auth.google_id_token.verify_oauth2_token", return_value=claims_payload):
        res2 = client.post("/api/auth/google", json={"credential": "header.payload.signature"})
    assert res2.status_code == 200
    assert res2.json()["created"] is False
    assert res2.json()["user"]["id"] == body["user"]["id"]

    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(User).where(User.email == "e2e.senior@gmail.com"))
        assert count == 1

    # Demo-login cannot impersonate a non-demo Google user
    impersonate = client.post("/api/auth/demo-login", json={"email": "e2e.senior@gmail.com"})
    assert impersonate.status_code == 404

    # Logout revokes the active session immediately
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert logout_res.json()["logged_out"] is True

    after_logout = client.get("/api/auth/me", headers=headers)
    assert after_logout.status_code == 401


def test_google_login_rejects_invalid_and_expired_tokens(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")

    with patch(
        "app.services.google_auth.google_id_token.verify_oauth2_token",
        side_effect=ValueError("Token expired, 1700000000 < 1700000100"),
    ):
        expired = client.post("/api/auth/google", json={"credential": "expired.token.value12345"})
    assert expired.status_code == 401
    assert "expired" in expired.json()["detail"].lower()

    with patch(
        "app.services.google_auth.google_id_token.verify_oauth2_token",
        side_effect=ValueError("Wrong number of segments in token"),
    ):
        invalid = client.post("/api/auth/google", json={"credential": "invalid.token.value12345"})
    assert invalid.status_code == 401

    bad_issuer_payload = {
        "iss": "https://evil.example.com",
        "aud": "test-google-client-id.apps.googleusercontent.com",
        "sub": "sub-evil",
        "email": "evil@example.com",
        "email_verified": True,
    }
    with patch("app.services.google_auth.google_id_token.verify_oauth2_token", return_value=bad_issuer_payload):
        bad_iss = client.post("/api/auth/google", json={"credential": "bad.issuer.token12345"})
    assert bad_iss.status_code == 401
    assert "issuer" in bad_iss.json()["detail"].lower()


def test_google_login_blocks_unsafe_demo_account_linking(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    demo_email_payload = {
        "iss": "https://accounts.google.com",
        "aud": "test-google-client-id.apps.googleusercontent.com",
        "sub": "google-sub-demo-collision",
        "email": "lakshmi.devi@example.com",
        "email_verified": True,
        "name": "Lakshmi Devi",
    }
    with patch("app.services.google_auth.google_id_token.verify_oauth2_token", return_value=demo_email_payload):
        res = client.post("/api/auth/google", json={"credential": "collision.token.value12345"})
    assert res.status_code == 409


def test_vercel_serverless_entrypoint_imports():
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from api.index import app as vercel_app

    vc = TestClient(vercel_app)
    res = vc.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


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
