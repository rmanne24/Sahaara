"""Regression tests for P1 backend stabilisation: lifespan, CORS, and SIEClient."""
from __future__ import annotations

from types import SimpleNamespace

import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.sie import SIEClient


def test_lifespan_startup_and_shutdown_health():
    with TestClient(app) as local_client:
        response = local_client.get("/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ok"
        assert body["database"] == "connected"


def test_cors_allows_configured_origin_and_blocks_unknown_origin(client: TestClient):
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert allowed.headers.get("access-control-allow-credentials") == "true"

    disallowed = client.get("/health", headers={"Origin": "https://untrusted.example.com"})
    assert disallowed.status_code == 200
    assert "access-control-allow-origin" not in disallowed.headers


def test_settings_cors_helpers_normalise_origins_and_credentials():
    explicit = Settings(CORS_ORIGINS="https://sahaara.vercel.app/, http://localhost:5173 ")
    assert explicit.cors_origin_list == ["https://sahaara.vercel.app", "http://localhost:5173"]
    assert explicit.cors_allow_credentials is True

    wildcard = Settings(CORS_ORIGINS="*")
    assert wildcard.cors_origin_list == ["*"]
    assert wildcard.cors_allow_credentials is False


def test_sie_client_missing_key_falls_back_cleanly():
    sie = SIEClient()
    sie.api_key = None
    assert sie.is_configured is False
    assert sie.status()["mode"] == "demo"
    assert sie.encode(["room rent"]) is None
    assert sie.score("room rent", [{"id": "1", "text": "Room rent"}]) is None
    assert sie.extract_entities("Sunrise Hospital", ["organization"]) is None
    assert sie.transcribe("note.webm", b"audio", "en") is None


def test_sie_client_failure_sets_last_error_and_success_clears_it(monkeypatch):
    sie = SIEClient()
    sie.api_key = "test-sie-key"

    def fail_post(url, json=None, headers=None, timeout=20.0):  # noqa: ARG001
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr("app.services.sie.httpx.post", fail_post)
    assert sie.encode(["room rent"]) is None
    assert sie.last_error is not None
    assert "ConnectError" in sie.last_error

    def ok_post(url, json=None, headers=None, timeout=20.0):  # noqa: ARG001
        return SimpleNamespace(
            status_code=200,
            headers={"content-type": "application/json"},
            raise_for_status=lambda: None,
            json=lambda: {"results": [{"dense": [0.1, 0.2, 0.3]}]},
        )

    monkeypatch.setattr("app.services.sie.httpx.post", ok_post)
    vectors = sie.encode(["room rent"])
    assert vectors == [[0.1, 0.2, 0.3]]
    assert sie.last_error is None


def test_sie_transcribe_success_clears_last_error(monkeypatch):
    sie = SIEClient()
    sie.api_key = "test-sie-key"
    sie.last_error = "stale error"

    def ok_transcribe(url, headers=None, files=None, data=None, timeout=60.0):  # noqa: ARG001
        return SimpleNamespace(
            status_code=200,
            raise_for_status=lambda: None,
            json=lambda: {"text": "Hospital bill claim", "language": "en"},
        )

    monkeypatch.setattr("app.services.sie.httpx.post", ok_transcribe)
    result = sie.transcribe("note.webm", b"audio", "en")
    assert result is not None
    assert result["text"] == "Hospital bill claim"
    assert sie.last_error is None
