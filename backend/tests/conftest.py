"""Test configuration.

Runs the whole suite against an isolated SQLite database and temporary storage,
with every external integration disabled so the deterministic demo adapters are
exercised. No network access is required.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

TMP_ROOT = Path(tempfile.mkdtemp(prefix="sahaara-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TMP_ROOT / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(TMP_ROOT / "storage")
os.environ["SIE_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "demo"
os.environ["STT_PROVIDER"] = "demo"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["APP_ENV"] = "test"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.scripts.seed import reset_demo  # noqa: E402


def pytest_sessionfinish(session, exitstatus):  # noqa: ARG001
    shutil.rmtree(TMP_ROOT, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def database():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        reset_demo(db)
    yield


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def _login(client: TestClient, role: str) -> dict:
    response = client.post("/api/auth/demo-login", json={"role": role})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture()
def senior(client: TestClient) -> dict:
    return _login(client, "senior")


@pytest.fixture()
def caregiver(client: TestClient) -> dict:
    return _login(client, "caregiver")


def auth_headers(session: dict) -> dict:
    return {"Authorization": f"Bearer {session['access_token']}"}


@pytest.fixture()
def senior_headers(senior: dict) -> dict:
    return auth_headers(senior)


@pytest.fixture()
def caregiver_headers(caregiver: dict) -> dict:
    return auth_headers(caregiver)


@pytest.fixture(scope="session")
def demo_state(database) -> dict:
    with SessionLocal() as db:
        from sqlalchemy import select

        from app.models import CaregiverPermission, Claim, User

        senior = db.scalar(select(User).where(User.role == "senior"))
        caregiver = db.scalar(select(User).where(User.role == "caregiver"))
        claim = db.scalar(select(Claim))
        link = db.scalar(select(CaregiverPermission))
        return {
            "senior_id": senior.id,
            "caregiver_id": caregiver.id,
            "claim_id": claim.id,
            "claim_reference": claim.reference,
            "caregiver_link_id": link.id,
        }


@pytest.fixture()
def sample_dir() -> Path:
    path = settings.STORAGE_DIR / "samples"
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture()
def new_claim(client: TestClient, senior_headers: dict) -> dict:
    response = client.post(
        "/api/claims",
        headers=senior_headers,
        json={
            "language": "en",
            "hospital_name": "Sunrise Multispeciality Hospital",
            "admission_date": "2026-12-04",
            "discharge_date": "2026-12-06",
            "transcript": "I was discharged from Sunrise Hospital yesterday. I need help with my reimbursement claim.",
            "source": "guided",
            "confirm": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
