"""Claim-pack PDF generation, disclaimer and audit trail."""
from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader


def _prepare_claim(client, headers):
    claim = client.post(
        "/api/claims",
        headers=headers,
        json={
            "language": "en",
            "hospital_name": "Sunrise Multispeciality Hospital",
            "admission_date": "2026-12-04",
            "discharge_date": "2026-12-06",
            "transcript": "I need help preparing my health insurance reimbursement claim.",
            "confirm": True,
        },
    ).json()
    for doc_type in ("policy", "discharge_summary", "hospital_bill", "bank_details"):
        response = client.post(
            f"/api/claims/{claim['id']}/documents/sample",
            headers=headers,
            data={"doc_type": doc_type},
        )
        assert response.status_code == 201, response.text
    return claim


def test_claim_pack_requires_confirmation(client, senior_headers):
    claim = _prepare_claim(client, senior_headers)
    response = client.post(
        f"/api/claims/{claim['id']}/claim-pack", headers=senior_headers, json={"confirm": False}
    )
    assert response.status_code == 400
    assert "confirm" in response.json()["detail"].lower()


def test_claim_pack_pdf_generation_and_disclaimer(client, senior_headers):
    claim = _prepare_claim(client, senior_headers)
    response = client.post(
        f"/api/claims/{claim['id']}/claim-pack",
        headers=senior_headers,
        json={"confirm": True, "language": "en"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["pack"]["status"] == "draft"
    assert body["pack"]["disclaimer"] == "DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER"
    assert body["pack"]["version"] == 1
    assert body["claim"]["status"] == "pack_generated"
    assert body["claim"]["stage"] == 5

    download = client.get(body["pack"]["download_url"], headers=senior_headers)
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")

    reader = PdfReader(BytesIO(download.content))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "DRAFT" in text and "NOT SUBMITTED TO INSURER" in text
    assert "Claimant details" in text
    assert "Lakshmi Devi" in text
    assert "Human reviewer approval" in text
    assert "Evidence references" in text
    assert "Section 3.1" in text
    assert "readiness" in text.lower()


def test_claim_pack_versions_increment(client, senior_headers):
    claim = _prepare_claim(client, senior_headers)
    first = client.post(
        f"/api/claims/{claim['id']}/claim-pack", headers=senior_headers, json={"confirm": True}
    ).json()
    second = client.post(
        f"/api/claims/{claim['id']}/claim-pack", headers=senior_headers, json={"confirm": True}
    ).json()
    assert second["pack"]["version"] == first["pack"]["version"] + 1

    packs = client.get(f"/api/claims/{claim['id']}/claim-packs", headers=senior_headers).json()["packs"]
    assert len(packs) == 2


def test_claim_pack_requires_documents(client, senior_headers):
    claim = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "hospital_name": "Sunrise Hospital", "confirm": True},
    ).json()
    response = client.post(
        f"/api/claims/{claim['id']}/claim-pack", headers=senior_headers, json={"confirm": True}
    )
    assert response.status_code == 400
    assert "documents" in response.json()["detail"].lower()


def test_caregiver_cannot_generate_pack(client, senior_headers, caregiver_headers):
    claim = _prepare_claim(client, senior_headers)
    invite = client.post(
        f"/api/claims/{claim['id']}/caregivers/invite",
        headers=senior_headers,
        json={
            "name": "Ananya Rao",
            "email": "ananya.rao@example.com",
            "permissions": [
                "view_progress",
                "view_documents",
                "upload_documents",
                "view_policy_explanations",
                "update_claim_information",
            ],
            "consent": True,
        },
    ).json()
    client.post(
        f"/api/caregivers/{invite['id']}/approve",
        headers=senior_headers,
        json={"otp": invite["demo_otp"]},
    )
    response = client.post(
        f"/api/claims/{claim['id']}/claim-pack", headers=caregiver_headers, json={"confirm": True}
    )
    assert response.status_code == 403
    assert "only the senior" in response.json()["detail"].lower()


def test_activity_timeline_is_chronological_and_attributed(client, senior_headers, demo_state):
    events = client.get(
        f"/api/claims/{demo_state['claim_id']}/activity", headers=senior_headers
    ).json()["events"]
    assert len(events) >= 15
    timestamps = [event["created_at"] for event in events]
    assert timestamps == sorted(timestamps)
    actor_types = {event["actor_type"] for event in events}
    assert {"senior", "ai"}.issubset(actor_types)
    assert any(event["event_type"] == "caregiver_invited" for event in events)
    assert any(event["event_type"] == "document_unreadable" for event in events)

