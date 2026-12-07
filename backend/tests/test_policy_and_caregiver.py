"""Policy retrieval, grounded answers and caregiver consent enforcement."""
from __future__ import annotations

from tests.conftest import auth_headers

ALL_PERMISSIONS = [
    "view_progress",
    "view_documents",
    "upload_documents",
    "view_policy_explanations",
    "update_claim_information",
]


def _ask(client, headers, claim_id, question, language="en"):
    return client.post(
        f"/api/claims/{claim_id}/policy/ask",
        headers=headers,
        json={"question": question, "language": language},
    )


def test_room_rent_clause_retrieval_and_citation(client, senior_headers, demo_state):
    response = _ask(client, senior_headers, demo_state["claim_id"], "How much room rent is covered?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["grounded"] is True
    top = body["citations"][0]
    assert top["section"] == "3.1"
    assert top["page"] == 4
    assert "1% of the Sum Insured" in top["quote"]
    assert "5,000" in body["answer"]
    assert body["retrieval"]["rerank_method"] in {"sie_rerank", "score_order_fallback"}


def test_policy_answer_is_localised(client, senior_headers, demo_state):
    body = _ask(
        client, senior_headers, demo_state["claim_id"], "What is the waiting period?", "te"
    ).json()
    assert body["grounded"] is True
    assert body["citations"][0]["section"] == "5.1"
    assert any(ord(char) > 0x0BFF for char in body["answer"])


def test_unavailable_policy_information_is_admitted(client, senior_headers, demo_state):
    body = _ask(
        client, senior_headers, demo_state["claim_id"], "Is maternity delivery covered in this policy?"
    ).json()
    assert body["grounded"] is False
    assert body["citations"] == []
    assert "could not find" in body["answer"].lower()


def test_claim_approval_guarantee_is_refused(client, senior_headers, demo_state):
    for question in (
        "Can you guarantee my claim will be approved?",
        "Will my claim definitely be paid?",
    ):
        body = _ask(client, senior_headers, demo_state["claim_id"], question).json()
        assert body["refused_guarantee"] is True
        assert "cannot promise" in body["answer"].lower()
        assert body["citations"] == []


def test_documents_required_question_cites_clause(client, senior_headers, demo_state):
    body = _ask(
        client, senior_headers, demo_state["claim_id"], "What documents are required for reimbursement?"
    ).json()
    assert body["citations"][0]["section"] == "6.1"
    assert "cancelled cheque" in body["citations"][0]["quote"].lower()


def test_policy_not_available_without_policy_document(client, senior_headers):
    claim = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "hospital_name": "Sunrise Hospital", "confirm": True},
    ).json()
    body = _ask(client, senior_headers, claim["id"], "How much room rent is covered?").json()
    assert body["grounded"] is False
    assert "do not have your policy" in body["answer"].lower()


def test_caregiver_without_policy_permission_denied(client, senior_headers, caregiver_headers):
    claim = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "hospital_name": "Sunrise Hospital", "confirm": True},
    ).json()
    client.post(
        f"/api/claims/{claim['id']}/documents/sample",
        headers=senior_headers,
        data={"doc_type": "policy"},
    )
    invite = client.post(
        f"/api/claims/{claim['id']}/caregivers/invite",
        headers=senior_headers,
        json={
            "name": "Ananya Rao",
            "email": "ananya.rao@example.com",
            "relationship_label": "Daughter",
            "permissions": ["view_progress"],
            "consent": True,
        },
    ).json()
    client.post(
        f"/api/caregivers/{invite['id']}/approve",
        headers=senior_headers,
        json={"otp": invite["demo_otp"]},
    )
    denied = _ask(client, caregiver_headers, claim["id"], "How much room rent is covered?")
    assert denied.status_code == 403
    assert "permission" in denied.json()["detail"].lower()

    # grant the scope and the same call succeeds
    client.patch(
        f"/api/caregivers/{invite['id']}/permissions",
        headers=senior_headers,
        json={"permissions": ["view_progress", "view_policy_explanations"]},
    )
    allowed = _ask(client, caregiver_headers, claim["id"], "How much room rent is covered?")
    assert allowed.status_code == 200
    assert allowed.json()["citations"][0]["section"] == "3.1"


def test_invitation_requires_explicit_consent(client, senior_headers, demo_state):
    response = client.post(
        f"/api/claims/{demo_state['claim_id']}/caregivers/invite",
        headers=senior_headers,
        json={
            "name": "Ravi Rao",
            "email": "ravi.rao@example.com",
            "permissions": ["view_progress"],
            "consent": False,
        },
    )
    assert response.status_code == 400
    assert "consent" in response.json()["detail"].lower()


def test_caregiver_invitation_and_otp_approval(client, senior_headers, demo_state):
    invite = client.post(
        f"/api/claims/{demo_state['claim_id']}/caregivers/invite",
        headers=senior_headers,
        json={
            "name": "Ravi Rao",
            "email": "ravi.rao@example.com",
            "relationship_label": "Son",
            "permissions": ["view_progress", "view_documents"],
            "consent": True,
        },
    )
    assert invite.status_code == 201, invite.text
    body = invite.json()
    assert body["status"] == "pending"
    assert body["demo_otp"]
    assert body["delivery"] == "demo"

    wrong = client.post(
        f"/api/caregivers/{body['id']}/approve",
        headers=senior_headers,
        json={"otp": "000000"},
    )
    assert wrong.status_code == 400

    approved = client.post(
        f"/api/caregivers/{body['id']}/approve",
        headers=senior_headers,
        json={"otp": body["demo_otp"]},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"
    assert approved.json()["caregiver_id"]

    listing = client.get(
        f"/api/claims/{demo_state['claim_id']}/caregivers", headers=senior_headers
    ).json()["caregivers"]
    assert any(c["invited_email"] == "ravi.rao@example.com" and c["status"] == "active" for c in listing)


def test_caregiver_dashboard_shows_shared_claim(client, caregiver_headers):
    overview = client.get("/api/caregiver/overview", headers=caregiver_headers).json()
    assert overview["claims"], "seeded caregiver should see the shared claim"
    shared = overview["claims"][0]
    assert shared["senior_name"] == "Lakshmi Devi"
    assert "view_progress" in shared["permissions"]
    assert shared["permissions"]


def test_unauthorised_caregiver_cannot_read_claim(client, senior_headers, caregiver_headers):
    claim = client.post(
        "/api/claims",
        headers=senior_headers,
        json={"language": "en", "hospital_name": "Unshared Hospital", "confirm": True},
    ).json()
    response = client.get(f"/api/claims/{claim['id']}", headers=caregiver_headers)
    assert response.status_code == 403


def test_caregiver_upload_and_permission_revocation(client, senior_headers, caregiver_headers):
    claim = client.post(
        "/api/claims",
        headers=senior_headers,
        json={
            "language": "en",
            "hospital_name": "Sunrise Multispeciality Hospital",
            "admission_date": "2026-12-04",
            "discharge_date": "2026-12-06",
            "confirm": True,
        },
    ).json()
    claim_id = claim["id"]
    client.post(
        f"/api/claims/{claim_id}/documents/sample",
        headers=senior_headers,
        data={"doc_type": "discharge_summary"},
    )

    invite = client.post(
        f"/api/claims/{claim_id}/caregivers/invite",
        headers=senior_headers,
        json={
            "name": "Ananya Rao",
            "email": "ananya.rao@example.com",
            "permissions": ALL_PERMISSIONS,
            "consent": True,
        },
    ).json()
    approved = client.post(
        f"/api/caregivers/{invite['id']}/approve",
        headers=senior_headers,
        json={"otp": invite["demo_otp"]},
    )
    assert approved.status_code == 200

    before = client.get(f"/api/claims/{claim_id}/readiness", headers=caregiver_headers).json()
    assert "missing_bank_details" in {i["code"] for i in before["issues"]}

    upload = client.post(
        f"/api/claims/{claim_id}/documents/sample",
        headers=caregiver_headers,
        data={"doc_type": "bank_details"},
    )
    assert upload.status_code == 201, upload.text
    after = upload.json()["readiness"]
    assert "bank_details" not in {item["doc_type"] for item in after["missing_documents"]}

    activity = client.get(f"/api/claims/{claim_id}/activity", headers=senior_headers).json()
    uploader = [
        event for event in activity["events"] if event["event_type"] == "document_uploaded"
        and event["metadata"].get("doc_type") == "bank_details"
    ]
    assert uploader and uploader[-1]["actor_type"] == "caregiver"
    assert uploader[-1]["actor_name"] == "Ananya Rao"

    revoked = client.delete(f"/api/caregivers/{invite['id']}", headers=senior_headers)
    assert revoked.status_code == 200
    denied = client.get(f"/api/claims/{claim_id}/readiness", headers=caregiver_headers)
    assert denied.status_code == 403


def test_caregiver_cannot_change_permissions(client, senior_headers, caregiver_headers, demo_state):
    response = client.patch(
        f"/api/caregivers/{demo_state['caregiver_link_id']}/permissions",
        headers=caregiver_headers,
        json={"permissions": ALL_PERMISSIONS},
    )
    assert response.status_code == 403


def test_permission_update_rejects_empty_set(client, senior_headers, demo_state):
    response = client.patch(
        f"/api/caregivers/{demo_state['caregiver_link_id']}/permissions",
        headers=senior_headers,
        json={"permissions": []},
    )
    assert response.status_code == 400


def test_caregiver_can_update_claim_fields(client, senior_headers, caregiver_headers, demo_state):
    response = client.patch(
        f"/api/claims/{demo_state['claim_id']}",
        headers=caregiver_headers,
        json={"admission_date": "2026-12-04"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["admission_date"] == "2026-12-04"
    codes = {issue["code"] for issue in body["readiness"]["issues"]}
    assert "conflicting_admission_dates" not in codes
