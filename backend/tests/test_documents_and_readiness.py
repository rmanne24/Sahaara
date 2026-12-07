"""Document upload, extraction, unreadable detection and readiness."""
from __future__ import annotations

import pytest

from tests.conftest import auth_headers


def test_seeded_claim_is_stage_two_with_known_issues(client, senior_headers, demo_state):
    claim = client.get(f"/api/claims/{demo_state['claim_id']}", headers=senior_headers).json()
    readiness = claim["readiness"]
    assert claim["stage"] == 2
    assert claim["readiness"]["score"] < 70
    codes = {issue["code"] for issue in readiness["issues"]}
    assert "conflicting_admission_dates" in codes
    assert "missing_bank_details" in codes
    assert "unreadable_document" in codes
    assert [doc["doc_type"] for doc in claim["documents"]].count("hospital_bill") == 3


def test_policy_upload_extracts_policy_number(client, senior_headers, new_claim, sample_dir):
    with open(sample_dir / "insurance_policy.pdf", "rb") as handle:
        response = client.post(
            f"/api/claims/{new_claim['id']}/documents",
            headers=senior_headers,
            files={"file": ("insurance_policy.pdf", handle, "application/pdf")},
            data={"doc_type": "policy"},
        )
    assert response.status_code == 201, response.text
    document = response.json()["document"]
    assert document["status"] == "processed"
    assert document["quality"] == "good"
    assert document["extraction_mode"] == "pdf_text_layer"
    fields = {field["field_name"]: field for field in document["fields"]}
    assert fields["policy_number"]["value"] == "NSP/2024/KA/8891347"
    assert fields["policy_number"]["source_page"] >= 1
    assert fields["policy_number"]["source_quote"]


def test_discharge_summary_extraction(client, senior_headers, demo_state):
    documents = client.get(
        f"/api/claims/{demo_state['claim_id']}/documents", headers=senior_headers
    ).json()["documents"]
    discharge = next(d for d in documents if d["doc_type"] == "discharge_summary")
    detail = client.get(f"/api/documents/{discharge['id']}", headers=senior_headers).json()
    fields = {f["field_name"]: f for f in detail["fields"]}
    assert fields["admission_date"]["value"] == "2026-12-04"
    assert fields["discharge_date"]["value"] == "2026-12-06"
    assert fields["diagnosis"]["value"].startswith("Acute gastroenteritis")
    assert fields["admission_date"]["confidence"] >= 0.7


def test_readable_bill_extraction(client, senior_headers, new_claim, sample_dir):
    with open(sample_dir / "hospital_bill_1042.pdf", "rb") as handle:
        response = client.post(
            f"/api/claims/{new_claim['id']}/documents",
            headers=senior_headers,
            files={"file": ("bill.pdf", handle, "application/pdf")},
            data={"doc_type": "hospital_bill"},
        )
    fields = {f["field_name"]: f for f in response.json()["document"]["fields"]}
    assert fields["bill_number"]["value"] == "SMC/2026/1042"
    assert fields["bill_amount"]["value"] == "84500.00"
    assert fields["admission_date"]["value"] == "2026-12-05"


def test_unreadable_bill_is_flagged(client, senior_headers, demo_state):
    documents = client.get(
        f"/api/claims/{demo_state['claim_id']}/documents", headers=senior_headers
    ).json()["documents"]
    bad = next(d for d in documents if d["original_filename"].endswith(".jpg"))
    assert bad["status"] == "failed"
    assert bad["quality"] == "unreadable"
    assert bad["ocr_confidence"] < 0.2
    assert "read" in (bad["processing_message"] or "").lower()


def test_upload_invalid_file_is_rejected(client, senior_headers, new_claim):
    response = client.post(
        f"/api/claims/{new_claim['id']}/documents",
        headers=senior_headers,
        files={"file": ("malware.exe", b"MZ\x90\x00binary", "application/x-msdownload")},
        data={"doc_type": "other"},
    )
    assert response.status_code == 400
    assert "not supported" in response.json()["detail"] or "PDF" in response.json()["detail"]


def test_upload_fake_pdf_extension_is_rejected(client, senior_headers, new_claim):
    response = client.post(
        f"/api/claims/{new_claim['id']}/documents",
        headers=senior_headers,
        files={"file": ("bill.pdf", b"not really a pdf", "application/pdf")},
        data={"doc_type": "hospital_bill"},
    )
    assert response.status_code == 400


def test_upload_empty_file_is_rejected(client, senior_headers, new_claim):
    response = client.post(
        f"/api/claims/{new_claim['id']}/documents",
        headers=senior_headers,
        files={"file": ("bill.pdf", b"", "application/pdf")},
        data={"doc_type": "hospital_bill"},
    )
    assert response.status_code == 400


def test_missing_bank_details_blocks_and_is_actionable(client, senior_headers, demo_state):
    readiness = client.get(
        f"/api/claims/{demo_state['claim_id']}/readiness", headers=senior_headers
    ).json()
    bank_issue = next(i for i in readiness["issues"] if i["code"] == "missing_bank_details")
    assert bank_issue["severity"] == "blocking"
    assert "/app/documents?upload=bank_details" in bank_issue["route"]
    assert bank_issue["message"]["te"] and bank_issue["message"]["hi"]


def test_conflicting_admission_dates_message(client, senior_headers, demo_state):
    readiness = client.get(
        f"/api/claims/{demo_state['claim_id']}/readiness", headers=senior_headers
    ).json()
    conflict = next(c for c in readiness["conflicts"] if c["field"] == "admission_date")
    assert set(conflict["values"]) == {"2026-12-04", "2026-12-05"}
    issue = next(i for i in readiness["issues"] if i["code"] == "conflicting_admission_dates")
    assert "different admission dates" in issue["message"]["en"]


def test_readiness_is_deterministic(client, senior_headers, demo_state):
    first = client.get(
        f"/api/claims/{demo_state['claim_id']}/readiness", headers=senior_headers
    ).json()
    second = client.get(
        f"/api/claims/{demo_state['claim_id']}/readiness", headers=senior_headers
    ).json()
    assert first["score"] == second["score"]
    assert first["base_score"] - first["penalty"] == first["score"]
    assert sum(check["weight"] for check in first["checks"]) == 100


def test_full_document_to_ready_flow(client, senior_headers, senior):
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

    for doc_type in ("policy", "discharge_summary", "hospital_bill", "prescription", "bank_details"):
        if doc_type == "bank_details":
            response = client.post(
                f"/api/claims/{claim_id}/documents/sample",
                headers=senior_headers,
                data={"doc_type": doc_type},
            )
        else:
            response = client.post(
                f"/api/claims/{claim_id}/documents/sample",
                headers=senior_headers,
                data={"doc_type": doc_type},
            )
        assert response.status_code == 201, response.text
        assert response.json()["demo_document"] is True

    readiness = client.get(f"/api/claims/{claim_id}/readiness", headers=senior_headers).json()
    assert readiness["missing_documents"] == []
    assert "conflicting_admission_dates" in {i["code"] for i in readiness["issues"]}
    assert readiness["stage"] == 3

    # Confirming the correct admission date resolves the conflict and completes the claim.
    confirmed = client.patch(
        f"/api/claims/{claim_id}",
        headers=senior_headers,
        json={"admission_date": "2026-12-04"},
    ).json()
    assert confirmed["readiness"]["score"] >= 90
    assert confirmed["readiness"]["band"] == "ready"
    assert confirmed["readiness"]["stage"] == 4
    assert confirmed["admission_date"] == "2026-12-04"
    assert confirmed["bill_amount"] == 84500.0
    assert confirmed["claimant_name"] == "Lakshmi Devi"


def test_document_deletion_requires_owner(client, senior_headers, caregiver_headers, new_claim):
    upload = client.post(
        f"/api/claims/{new_claim['id']}/documents/sample",
        headers=senior_headers,
        data={"doc_type": "policy"},
    )
    document_id = upload.json()["document"]["id"]

    # No caregiver permission on this claim yet
    denied = client.delete(f"/api/documents/{document_id}", headers=caregiver_headers)
    assert denied.status_code == 403

    deleted = client.delete(f"/api/documents/{document_id}", headers=senior_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/documents/{document_id}", headers=senior_headers).status_code == 404


def test_document_file_can_be_previewed(client, senior_headers, demo_state):
    documents = client.get(
        f"/api/claims/{demo_state['claim_id']}/documents", headers=senior_headers
    ).json()["documents"]
    policy = next(d for d in documents if d["doc_type"] == "policy")
    response = client.get(
        f"/api/documents/{policy['id']}/file?inline=true", headers=senior_headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


@pytest.mark.parametrize("bad_type", ["banana", "unknown"])
def test_unknown_document_type_rejected(client, senior_headers, new_claim, sample_dir, bad_type):
    with open(sample_dir / "prescription.pdf", "rb") as handle:
        response = client.post(
            f"/api/claims/{new_claim['id']}/documents",
            headers=senior_headers,
            files={"file": ("prescription.pdf", handle, "application/pdf")},
            data={"doc_type": bad_type},
        )
    assert response.status_code == 400
