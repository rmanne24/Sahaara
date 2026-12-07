"""Google sign-in wiring and the public guided-demo page."""
from __future__ import annotations

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Claim, User
from app.scripts.seed import seed_personal_claim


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
