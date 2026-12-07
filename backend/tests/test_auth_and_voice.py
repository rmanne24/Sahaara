"""Auth, demo personas and multilingual voice intake."""
from __future__ import annotations

import pytest

from tests.conftest import auth_headers


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_swagger_docs_available(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/api/claims" in schema["paths"]
    assert "/api/voice/transcribe" in schema["paths"]


def test_demo_login_and_me(client):
    login = client.post("/api/auth/demo-login", json={"role": "senior"})
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "senior"
    headers = auth_headers(login.json())
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "lakshmi.devi@example.com"


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_demo_users_public_list(client):
    users = client.get("/api/auth/demo-users").json()["users"]
    roles = {user["role"] for user in users}
    assert roles == {"senior", "caregiver"}


def test_language_switch_persists(client, senior):
    headers = auth_headers(senior)
    response = client.patch("/api/auth/me", headers=headers, json={"language": "te"})
    assert response.status_code == 200
    assert response.json()["language"] == "te"
    assert client.get("/api/auth/me", headers=headers).json()["language"] == "te"
    client.patch("/api/auth/me", headers=headers, json={"language": "en"})


def test_english_voice_intake_demo_mode(client):
    response = client.post(
        "/api/voice/transcribe",
        files={"audio": ("note.webm", b"fake-audio-bytes" * 40, "audio/webm")},
        data={"language": "en"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert body["is_demo"] is True
    assert "Sunrise Hospital" in body["transcript"]
    assert body["intake"]["claim_type"] == "reimbursement"
    assert body["intake"]["hospital_name"] == "Sunrise"


def test_telugu_voice_intake_detects_language(client):
    response = client.post(
        "/api/voice/transcribe",
        files={"audio": ("note.webm", b"fake-audio-bytes" * 40, "audio/webm")},
        data={"language": "te"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["is_demo"] is True
    assert body["language"] == "te"
    assert body["intake"]["language"] == "te"
    assert body["transcript"].strip()
    assert "reimbursement" in body["intake"]["intents"]
    assert "hospitalisation" in body["intake"]["intents"]


def test_hindi_voice_intake_detects_language(client):
    body = client.post(
        "/api/voice/transcribe",
        files={"audio": ("note.webm", b"audio" * 100, "audio/webm")},
        data={"language": "hi"},
    ).json()
    assert body["language"] == "hi"
    assert body["intake"]["language"] == "hi"
    assert "hospitalisation" in body["intake"]["intents"]


def test_empty_audio_is_reported_not_faked(client):
    response = client.post(
        "/api/voice/transcribe",
        files={"audio": ("note.webm", b"", "audio/webm")},
        data={"language": "en"},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_voice_claim_creation_from_transcript(client, senior_headers):
    transcript = (
        "I was discharged from Sunrise Hospital yesterday. "
        "I need help preparing my health insurance reimbursement claim."
    )
    response = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "transcript": transcript, "source": "voice", "confirm": True},
    )
    assert response.status_code == 201, response.text
    claim = response.json()
    assert claim["hospital_name"] == "Sunrise"
    assert claim["status"] in {"in_progress", "draft"}
    assert claim["stage"] in {1, 2}
    assert claim["intent_transcript"] == transcript
    # A fresh voice claim has no documents yet, so the next step is the policy.
    assert claim["next_action"]["code"].startswith("missing_")


def test_claim_requires_confirmation(client, senior_headers):
    response = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "hospital_name": "Sunrise Hospital", "confirm": False},
    )
    assert response.status_code == 400
    assert "confirm" in response.json()["detail"].lower()


def test_claim_rejects_impossible_dates(client, senior_headers):
    response = client.post(
        "/api/claims",
        headers=senior_headers,
        json={
            "language": "en",
            "hospital_name": "Sunrise Hospital",
            "admission_date": "2026-12-06",
            "discharge_date": "2026-12-04",
            "confirm": True,
        },
    )
    assert response.status_code == 422


def test_caregiver_cannot_create_claim(client, caregiver_headers):
    response = client.post(
        "/api/claims",
        headers=caregiver_headers,
        json={"language": "en", "hospital_name": "X Hospital", "confirm": True},
    )
    assert response.status_code == 403


@pytest.mark.parametrize("path", ["/api/system/status", "/api/permissions/scopes"])
def test_transparency_endpoints(client, path):
    response = client.get(path)
    assert response.status_code == 200
