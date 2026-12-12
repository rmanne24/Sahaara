"""Offline unit and integration tests for P2.2.1 policy PDF ingestion & indexing."""
from __future__ import annotations

import io
from types import SimpleNamespace

from reportlab.pdfgen import canvas
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Claim, Document, ExtractedField, PolicyClause, User
from app.orchestrator import orchestrator
from app.services.policy_parser import classify_clause_type, parse_policy_pages


def _build_pdf_bytes(pages: list[list[str]]) -> bytes:
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    for page_lines in pages:
        y = 760
        for line in page_lines:
            pdf.drawString(50, y, line)
            y -= 18
        pdf.showPage()
    pdf.save()
    return buf.getvalue()


def test_parser_numbered_headings_multipage_and_page_preservation():
    page1 = (
        "3.1 Room Rent Limits\n"
        "Room rent charges are payable up to 1% of Sum Insured per day.\n"
        "Section 4.1: Pre-hospitalisation\n"
        "Expenses incurred 60 days before admission are covered."
    )
    page2 = (
        "Clause 5 - Waiting Periods\n"
        "An initial waiting period of 30 days applies to all illnesses.\n"
        "6.1 Exclusions\n"
        "Cosmetic surgery is excluded and not covered under this policy."
    )

    result = parse_policy_pages([page1, page2])
    assert result.has_meaningful_content is True
    assert len(result.clauses) == 4

    c1, c2, c3, c4 = result.clauses
    assert (c1.section, c1.page, c1.clause_type) == ("3.1", 1, "limit")
    assert (c2.section, c2.page, c2.clause_type) == ("4.1", 1, "coverage")
    assert (c3.section, c3.page, c3.clause_type) == ("5", 2, "waiting_period")
    assert (c4.section, c4.page, c4.clause_type) == ("6.1", 2, "exclusion")
    # Page boundaries never merge
    assert "Cosmetic surgery" not in c1.text
    assert "Room rent" not in c3.text


def test_parser_unnumbered_headings_and_paragraph_fallback():
    page1 = (
        "Exclusions\n"
        "Dental treatment is not covered unless caused by an accident.\n\n"
        "Documents Required for Reimbursement\n"
        "Submit the completed claim form, discharge summary, and original bills."
    )
    res1 = parse_policy_pages([page1])
    assert res1.has_meaningful_content is True
    assert len(res1.clauses) == 2
    assert res1.clauses[0].clause_type == "exclusion"
    assert res1.clauses[1].clause_type == "documents_required"

    # Completely unheaded multi-paragraph page
    page2 = (
        "Notice of claim must be given within seven days of hospitalisation as a policy condition.\n\n"
        "Ambulance charges are payable up to two thousand rupees per hospitalisation."
    )
    res2 = parse_policy_pages([page2])
    assert res2.has_meaningful_content is True
    assert len(res2.clauses) == 2
    assert res2.clauses[0].page == 1
    assert res2.clauses[0].clause_type == "condition"
    assert res2.clauses[1].clause_type == "limit"


def test_parser_long_section_chunking_with_overlap():
    words = [f"clauseword{i}" for i in range(320)]
    page = "2.1 General Conditions\n" + " ".join(words)
    result = parse_policy_pages([page], max_words=200, overlap_words=30)
    assert result.has_meaningful_content is True
    assert len(result.clauses) == 2
    assert result.clauses[0].section == "2.1 (1/2)"
    assert result.clauses[1].section == "2.1 (2/2)"
    assert result.clauses[1].text.split()[0] == "clauseword170"


def test_parser_empty_and_unreadable_policy_returns_no_meaningful_content():
    empty = parse_policy_pages(["", "   "])
    assert empty.has_meaningful_content is False
    assert empty.clauses == []
    assert empty.reason

    tiny = parse_policy_pages(["1234"])
    assert tiny.has_meaningful_content is False


def test_classification_covers_all_clause_types():
    assert classify_clause_type("Coverage", "Hospitalisation expenses are payable.") == "coverage"
    assert classify_clause_type("Exclusions", "War injuries are not covered.") == "exclusion"
    assert classify_clause_type("Waiting Period", "30 days initial waiting period.") == "waiting_period"
    assert classify_clause_type("Sub-limit", "Room rent up to Rs. 5000 per day.") == "limit"
    assert classify_clause_type("Documents Required", "Submit cancelled cheque and claim form.") == "documents_required"
    assert classify_clause_type("Notice", "Notice of claim is a mandatory condition.") == "condition"
    assert classify_clause_type("Overview", "This booklet describes the plan.") == "general"


def test_real_uploaded_policy_pdf_indexes_without_synthetic_fallback(client, senior_headers, new_claim):
    claim_id = new_claim["id"]
    pdf_bytes = _build_pdf_bytes(
        [
            [
                "1.1 Coverage Scope",
                "Inpatient hospitalisation expenses are payable for minimum 24 hours stay.",
            ],
            [
                "2.1 Permanent Exclusions",
                "Experimental treatments are excluded and not covered under this policy.",
            ],
        ]
    )

    upload = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("my-real-policy.pdf", pdf_bytes, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["document"]["id"]

    clauses_resp = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers)
    assert clauses_resp.status_code == 200
    clauses = clauses_resp.json()["clauses"]
    assert len(clauses) == 2
    assert all(c["document_id"] == doc_id for c in clauses)
    assert all(c["source"] == "parsed_pdf" for c in clauses)
    assert {c["page"] for c in clauses} == {1, 2}
    # Must NOT fall back to synthetic POLICY_CLAUSES ("Nirvaha" / "3.1")
    assert all("Nirvaha" not in c["text"] for c in clauses)
    assert all(c["section"] != "3.1" for c in clauses)


def test_empty_pdf_policy_marks_failed_and_does_not_seed_synthetic(client, senior_headers, new_claim):
    claim_id = new_claim["id"]
    empty_pdf = _build_pdf_bytes([[""]])

    upload = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("blank-scan.pdf", empty_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["document"]["status"] == "failed"

    clauses_resp = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers)
    assert clauses_resp.json()["clauses"] == []


def test_reprocessing_dedup_embedding_cache_and_invalidation(monkeypatch):
    encode_calls: list[list[str]] = []

    class _MockSIE:
        is_configured = True

        def encode(self, texts: list[str], is_query: bool = False):  # noqa: ARG002
            encode_calls.append(list(texts))
            return [[float(idx + 1), 0.5] for idx, _ in enumerate(texts)]

    monkeypatch.setattr("app.services.retrieval.sie_client", _MockSIE())

    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9910",
            senior_id=senior.id,
            title="Policy Reprocess Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(claim)
        db.flush()

        doc = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type="policy",
            original_filename="policy-v1.pdf",
            stored_path="policy-v1.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
            is_synthetic=False,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)

        pages_v1 = [
            "1.1 Coverage\nHospitalisation expenses are payable after 24 hours.\n"
            "2.1 Waiting Period\nInitial waiting period is 30 days from policy start."
        ]
        res1 = orchestrator.index_policy_document(db, claim, doc, pages=pages_v1)
        assert res1["semantic_index"] is True
        assert len(encode_calls) == 1
        assert len(encode_calls[0]) == 2

        # Unchanged reprocess: no duplicate clauses and 0 new encode calls
        res2 = orchestrator.index_policy_document(db, claim, doc, pages=pages_v1)
        assert res2["clauses"] == 2
        assert len(encode_calls) == 1

        # Changed text on 2.1 invalidates only 2.1's embedding and re-encodes only 1 clause
        pages_v2 = [
            "1.1 Coverage\nHospitalisation expenses are payable after 24 hours.\n"
            "2.1 Waiting Period\nInitial waiting period is 45 days from policy start."
        ]
        orchestrator.index_policy_document(db, claim, doc, pages=pages_v2)
        assert len(encode_calls) == 2
        assert len(encode_calls[1]) == 1
        assert "45 days" in encode_calls[1][0]

        db.delete(claim)
        db.commit()


def test_replacement_and_multiple_versions_and_delete_preservation(client, senior_headers, new_claim):
    claim_id = new_claim["id"]
    pdf_a = _build_pdf_bytes([["1.1 Coverage A", "Policy A covers general ward room rent up to Rs 3000."]])
    pdf_b = _build_pdf_bytes([["1.1 Coverage B", "Policy B covers ICU charges up to Rs 8000 per day."]])
    pdf_a2 = _build_pdf_bytes([["1.1 Coverage A2", "Policy A2 covers general ward room rent up to Rs 4000."]])

    up_a = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("policy-a.pdf", pdf_a, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    doc_a_id = up_a.json()["document"]["id"]

    up_b = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("policy-b.pdf", pdf_b, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    doc_b_id = up_b.json()["document"]["id"]

    # Both versions remain separately identifiable
    clauses_both = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert {c["document_id"] for c in clauses_both} == {doc_a_id, doc_b_id}

    # Replace ONLY doc_a with pdf_a2; doc_b clauses remain untouched
    up_a2 = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("policy-a2.pdf", pdf_a2, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": doc_a_id, "process_now": "true"},
    )
    assert up_a2.status_code == 201
    doc_a2_id = up_a2.json()["document"]["id"]

    clauses_after_replace = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert {c["document_id"] for c in clauses_after_replace} == {doc_a2_id, doc_b_id}
    assert all(c["section"] != "1.1 Coverage A" for c in clauses_after_replace)

    # Deleting doc_b preserves its historical clause row with document_id=None (SET NULL)
    del_resp = client.delete(f"/api/documents/{doc_b_id}", headers=senior_headers)
    assert del_resp.status_code == 200
    clauses_after_delete = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert any(c["document_id"] is None and "Policy B" in c["text"] for c in clauses_after_delete)
    assert any(c["document_id"] == doc_a2_id for c in clauses_after_delete)


def test_sie_failure_fallback_and_legacy_clause_compatibility(monkeypatch):
    class _FailingSIE:
        is_configured = True

        def encode(self, texts: list[str], is_query: bool = False):  # noqa: ARG002
            return None

    monkeypatch.setattr("app.services.retrieval.sie_client", _FailingSIE())

    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9911",
            senior_id=senior.id,
            title="SIE Failure & Legacy Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(claim)
        db.flush()

        # Legacy clause with document_id=None and defaults
        legacy = PolicyClause(
            claim_id=claim.id,
            section="9.9",
            heading="Legacy Clause",
            text="Legacy clause wording remains readable.",
            page=1,
            keywords="legacy wording",
            simple_explanation={},
        )
        db.add(legacy)
        db.flush()
        assert legacy.document_id is None
        assert legacy.clause_type == "general"
        assert legacy.source == "seed_template"

        doc = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type="policy",
            original_filename="policy-fail-sie.pdf",
            stored_path="policy-fail-sie.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
            is_synthetic=False,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)

        res = orchestrator.index_policy_document(
            db, claim, doc, pages=["1.1 Coverage\nHospitalisation expenses are payable."]
        )
        assert res["has_meaningful_content"] is True
        assert res["semantic_index"] is False
        assert res["mode"] == "lexical_fallback"

        db.delete(claim)
        db.commit()


def test_unreadable_replacement_preserves_old_policy_and_clauses(client, senior_headers, new_claim):
    claim_id = new_claim["id"]
    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    other_pdf = _build_pdf_bytes([["2.1 Other Version", "Other policy version remains intact."]])
    blank_pdf = _build_pdf_bytes([[""]])

    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    good_id = up_good.json()["document"]["id"]

    up_other = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("other-policy.pdf", other_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    other_id = up_other.json()["document"]["id"]

    # Attempt to replace good_id with an unreadable blank PDF
    rep_fail = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("blank-replacement.pdf", blank_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "true"},
    )
    assert rep_fail.status_code == 201, rep_fail.text
    assert rep_fail.json()["replaced"] is False
    assert rep_fail.json()["document"]["status"] == "failed"

    # Both old documents and all their clauses remain intact
    docs = client.get(f"/api/claims/{claim_id}/documents", headers=senior_headers).json()["documents"]
    assert {good_id, other_id} <= {d["id"] for d in docs}
    clauses = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert {good_id, other_id} <= {c["document_id"] for c in clauses}


def test_replacement_processing_exception_preserves_old_policy(client, senior_headers, new_claim, monkeypatch):
    claim_id = new_claim["id"]
    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])

    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    good_id = up_good.json()["document"]["id"]

    def explode(*_args, **_kwargs):
        raise RuntimeError("simulated parser crash")

    monkeypatch.setattr("app.api.routes.documents.orchestrator.process_document", explode)

    rep_err = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("crash-replacement.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "true"},
    )
    assert rep_err.status_code == 500

    docs = client.get(f"/api/claims/{claim_id}/documents", headers=senior_headers).json()["documents"]
    assert good_id in {d["id"] for d in docs}
    clauses = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert any(c["document_id"] == good_id for c in clauses)


def test_replacement_rejects_document_from_another_claim_without_saving_file(
    client, senior_headers, new_claim, demo_state, monkeypatch
):
    other_claim_id = demo_state["claim_id"]
    other_docs = client.get(f"/api/claims/{other_claim_id}/documents", headers=senior_headers).json()["documents"]
    foreign_doc_id = other_docs[0]["id"]

    save_calls: list[str] = []
    monkeypatch.setattr(
        "app.api.routes.documents.save_upload",
        lambda *_args, **_kwargs: save_calls.append("called"),
    )

    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    resp = client.post(
        f"/api/claims/{new_claim['id']}/documents",
        headers=senior_headers,
        files={"file": ("cross-claim.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": foreign_doc_id, "process_now": "true"},
    )
    assert resp.status_code == 403
    assert "another claim" in resp.json()["detail"].lower()
    assert save_calls == []
    docs = client.get(f"/api/claims/{new_claim['id']}/documents", headers=senior_headers).json()["documents"]
    assert docs == []


def test_deferred_replacement_rejected_while_ordinary_deferred_upload_works(
    client, senior_headers, new_claim, monkeypatch
):
    claim_id = new_claim["id"]
    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    good_id = up_good.json()["document"]["id"]

    save_calls: list[str] = []
    from app.services.storage import save_upload as real_save_upload

    def tracked_save(*args, **kwargs):
        save_calls.append("called")
        return real_save_upload(*args, **kwargs)

    monkeypatch.setattr("app.api.routes.documents.save_upload", tracked_save)

    # Deferred replacement rejected with 400 before saving file
    deferred_rep = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("deferred-replace.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "false"},
    )
    assert deferred_rep.status_code == 400
    assert save_calls == []

    # Ordinary deferred upload still works
    deferred_ordinary = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("deferred-ordinary.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "other", "process_now": "false"},
    )
    assert deferred_ordinary.status_code == 201
    assert deferred_ordinary.json()["document"]["status"] == "uploaded"
    assert len(save_calls) == 1


def test_replacement_mid_processing_exception_cleans_partial_fields(
    client, senior_headers, new_claim, monkeypatch
):
    claim_id = new_claim["id"]
    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    good_id = up_good.json()["document"]["id"]

    # Simulate failure inside index_policy_document AFTER extract_claim_information committed fields
    def fail_index(*_args, **_kwargs):
        raise RuntimeError("simulated mid-processing failure")

    monkeypatch.setattr("app.orchestrator.orchestrator.index_policy_document", fail_index)

    replacement_pdf = _build_pdf_bytes(
        [
            [
                "Policy Number: POL-NEW-999",
                "1.1 Coverage",
                "New policy wording.",
            ]
        ]
    )
    resp = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("mid-crash.pdf", replacement_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "true"},
    )
    assert resp.status_code == 500

    # Old policy & its clauses remain intact
    clauses = client.get(f"/api/claims/{claim_id}/policy/clauses", headers=senior_headers).json()["clauses"]
    assert any(c["document_id"] == good_id for c in clauses)

    # Failed new document has no partial extracted fields left behind
    with SessionLocal() as db:
        failed_doc = db.scalar(
            select(Document).where(Document.claim_id == claim_id, Document.original_filename == "mid-crash.pdf")
        )
        assert failed_doc is not None
        assert failed_doc.status == "failed"
        partial_fields = list(
            db.scalars(select(ExtractedField).where(ExtractedField.document_id == failed_doc.id))
        )
        assert partial_fields == []


def test_retrieval_indexing_failure_cleans_new_clauses_and_preserves_existing(
    client, senior_headers, new_claim, monkeypatch
):
    claim_id = new_claim["id"]
    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert up_good.status_code == 201
    good_id = up_good.json()["document"]["id"]

    def crash_retrieval(*_args, **_kwargs):
        raise RuntimeError("simulated retrieval index crash")

    monkeypatch.setattr("app.orchestrator.retrieval.index_policy_clauses", crash_retrieval)

    new_pdf = _build_pdf_bytes(
        [
            [
                "Policy Number: POL-NEW-888",
                "1.1 Coverage",
                "New policy wording for inpatient hospitalisation.",
            ]
        ]
    )
    resp = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("fail-index.pdf", new_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "true"},
    )
    assert resp.status_code == 500

    with SessionLocal() as db:
        failed_doc = db.scalar(
            select(Document).where(Document.claim_id == claim_id, Document.original_filename == "fail-index.pdf")
        )
        assert failed_doc is not None
        assert failed_doc.status == "failed"

        new_clauses = list(db.scalars(select(PolicyClause).where(PolicyClause.document_id == failed_doc.id)))
        assert new_clauses == []

        new_fields = list(db.scalars(select(ExtractedField).where(ExtractedField.document_id == failed_doc.id)))
        assert new_fields == []

        old_clauses = list(db.scalars(select(PolicyClause).where(PolicyClause.document_id == good_id)))
        assert len(old_clauses) >= 1


def test_unparseable_policy_cleans_extracted_fields_and_preserves_other_docs(
    client, senior_headers, new_claim
):
    claim_id = new_claim["id"]
    bill_pdf = _build_pdf_bytes(
        [
            [
                "Hospital: Apollo Hospital",
                "Total Amount: Rs. 15000",
                "Bill Number: BILL-1001",
            ]
        ]
    )
    up_bill = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("bill.pdf", bill_pdf, "application/pdf")},
        data={"doc_type": "hospital_bill", "process_now": "true"},
    )
    assert up_bill.status_code == 201
    bill_id = up_bill.json()["document"]["id"]

    good_pdf = _build_pdf_bytes([["1.1 Coverage", "Good policy covers inpatient hospitalisation."]])
    up_good = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("good-policy.pdf", good_pdf, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert up_good.status_code == 201
    good_id = up_good.json()["document"]["id"]

    # OCR succeeds and extracts policy_number, but text is too short/unstructured for policy clause parsing
    unparseable_pdf = _build_pdf_bytes([["Policy Number: POL-UNPARSEABLE-123"]])
    rep_fail = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("unparseable-policy.pdf", unparseable_pdf, "application/pdf")},
        data={"doc_type": "policy", "replace_document_id": good_id, "process_now": "true"},
    )
    assert rep_fail.status_code == 201, rep_fail.text
    assert rep_fail.json()["replaced"] is False
    assert rep_fail.json()["document"]["status"] == "failed"

    with SessionLocal() as db:
        failed_doc = db.scalar(
            select(Document).where(
                Document.claim_id == claim_id,
                Document.original_filename == "unparseable-policy.pdf",
            )
        )
        assert failed_doc is not None
        assert failed_doc.status == "failed"

        failed_fields = list(db.scalars(select(ExtractedField).where(ExtractedField.document_id == failed_doc.id)))
        assert failed_fields == []

        failed_clauses = list(db.scalars(select(PolicyClause).where(PolicyClause.document_id == failed_doc.id)))
        assert failed_clauses == []

        # No fallback to synthetic seed_template clauses
        seed_clauses = list(
            db.scalars(
                select(PolicyClause).where(
                    PolicyClause.claim_id == claim_id,
                    PolicyClause.source == "seed_template",
                )
            )
        )
        assert seed_clauses == []

        # Other documents' extracted fields and old policy clauses remain intact
        bill_fields = list(db.scalars(select(ExtractedField).where(ExtractedField.document_id == bill_id)))
        assert len(bill_fields) >= 1

        old_clauses = list(db.scalars(select(PolicyClause).where(PolicyClause.document_id == good_id)))
        assert len(old_clauses) >= 1


def test_clause_type_intent_prioritization_for_waiting_exclusion_limit_and_docs():
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9921",
            senior_id=senior.id,
            title="Clause Type Intent Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(claim)
        db.flush()

        doc = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type="policy",
            original_filename="intent-policy.pdf",
            stored_path="intent-policy.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
            is_synthetic=False,
        )
        db.add(doc)
        db.flush()

        clauses = [
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="2.1",
                heading="General Hospitalisation Coverage",
                text="Inpatient hospitalisation expenses for cataract surgery are covered.",
                page=1,
                clause_type="coverage",
                source="parsed_pdf",
                keywords="hospitalisation cataract surgery covered",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="5.1",
                heading="Waiting Period",
                text="A waiting period of 24 months applies to cataract surgery.",
                page=2,
                clause_type="waiting_period",
                source="parsed_pdf",
                keywords="waiting period cataract surgery",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="5.2",
                heading="Notice Condition",
                text="Intimation for cataract surgery must be submitted within 48 hours.",
                page=2,
                clause_type="condition",
                source="parsed_pdf",
                keywords="cataract surgery condition",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="6.1",
                heading="Cosmetic Exclusions",
                text="Cosmetic surgery and dental implants are excluded unless due to accident.",
                page=3,
                clause_type="exclusion",
                source="parsed_pdf",
                keywords="cosmetic surgery dental excluded",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="6.2",
                heading="Accident Coverage",
                text="Reconstructive surgery after an accident is covered under this policy.",
                page=3,
                clause_type="coverage",
                source="parsed_pdf",
                keywords="accident surgery covered",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="3.1",
                heading="Room Rent Limit",
                text="Room rent is capped up to 1% of sum insured per day.",
                page=4,
                clause_type="limit",
                source="parsed_pdf",
                keywords="room rent limit cap",
                simple_explanation={},
            ),
            PolicyClause(
                claim_id=claim.id,
                document_id=doc.id,
                section="7.1",
                heading="Documents Required",
                text="Submit claim form, discharge summary, and original bills for reimbursement.",
                page=5,
                clause_type="documents_required",
                source="parsed_pdf",
                keywords="documents required claim form discharge summary",
                simple_explanation={},
            ),
        ]
        db.add_all(clauses)
        db.commit()
        db.refresh(claim)

        from app.services.retrieval import retrieve_policy_clauses

        wp = retrieve_policy_clauses(db, claim, "What is the waiting period for cataract surgery?")
        assert wp[0]["clause_type"] == "waiting_period"
        assert any(c["clause_type"] == "condition" for c in wp)

        excl = retrieve_policy_clauses(db, claim, "Is cosmetic surgery after an accident excluded?")
        assert excl[0]["clause_type"] == "exclusion"
        assert any(c["clause_type"] == "coverage" for c in excl)

        lim = retrieve_policy_clauses(db, claim, "What is the room rent limit?")
        assert lim[0]["clause_type"] == "limit"

        docs = retrieve_policy_clauses(db, claim, "What documents are required for reimbursement?")
        assert docs[0]["clause_type"] == "documents_required"

        db.delete(claim)
        db.commit()


def test_sie_rerank_sorts_unsorted_and_handles_missing_scores(monkeypatch):
    from app.services.retrieval import rerank_policy_results

    candidates = [
        {"id": "c1", "heading": "H1", "text": "Room rent limit", "score": 4.0},
        {"id": "c2", "heading": "H2", "text": "ICU limit", "score": 3.5},
        {"id": "c3", "heading": "H3", "text": "Weak tail", "score": 2.1},
    ]

    class _UnsortedSIE:
        is_configured = True

        def score(self, _query, _items):
            return [
                {"id": "c3", "score": -1.5},
                {"id": "c1", "score": 0.4},
                {"id": "c2", "score": 2.3},
            ]

    monkeypatch.setattr("app.services.retrieval.sie_client", _UnsortedSIE())
    reranked, method = rerank_policy_results("icu limit", candidates)
    assert method == "sie_rerank"
    assert [c["id"] for c in reranked] == ["c2", "c1"]
    assert reranked[0]["rerank_score"] == 2.3

    class _MissingScoreSIE:
        is_configured = True

        def score(self, _query, _items):
            return [
                {"id": "c2", "rank": 1},
                {"id": "c1", "rank": 2},
            ]

    monkeypatch.setattr("app.services.retrieval.sie_client", _MissingScoreSIE())
    reranked_missing, method_missing = rerank_policy_results("icu limit", candidates)
    assert method_missing == "sie_rerank"
    assert [c["id"] for c in reranked_missing] == ["c2", "c1"]
    assert "rerank_score" not in reranked_missing[0]


def test_weak_tail_candidate_filtering():
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9922",
            senior_id=senior.id,
            title="Weak Tail Filter Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(claim)
        db.flush()
        doc = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type="policy",
            original_filename="tail-policy.pdf",
            stored_path="tail-policy.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
            is_synthetic=False,
        )
        db.add(doc)
        db.flush()

        strong = PolicyClause(
            claim_id=claim.id,
            document_id=doc.id,
            section="3.1",
            heading="Room Rent Limit",
            text="Room rent charges are payable up to Rs. 5,000 per day.",
            page=1,
            clause_type="limit",
            source="parsed_pdf",
            keywords="room rent limit per day",
            simple_explanation={},
        )
        weak_noise = PolicyClause(
            claim_id=claim.id,
            document_id=doc.id,
            section="9.1",
            heading="Arbitration",
            text="Any dispute regarding rental equipment shall be resolved in Mumbai.",
            page=9,
            clause_type="general",
            source="parsed_pdf",
            keywords="arbitration dispute",
            simple_explanation={},
        )
        db.add_all([strong, weak_noise])
        db.commit()
        db.refresh(claim)

        from app.services.retrieval import retrieve_policy_clauses

        results = retrieve_policy_clauses(db, claim, "What is the room rent limit?")
        assert [r["section"] for r in results] == ["3.1"]

        db.delete(claim)
        db.commit()


def test_multi_document_provenance_seed_exclusion_and_legacy_fallback(client, senior_headers, new_claim):
    claim_id = new_claim["id"]
    pdf_a = _build_pdf_bytes([["3.1 Room Rent", "Room rent is payable up to Rs. 5,000 per day."]])
    pdf_b = _build_pdf_bytes([["5.1 Waiting Period", "Pre-existing diseases have a 36 month waiting period."]])

    up_a = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("base-policy.pdf", pdf_a, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert up_a.status_code == 201
    doc_a_id = up_a.json()["document"]["id"]

    up_b = client.post(
        f"/api/claims/{claim_id}/documents",
        headers=senior_headers,
        files={"file": ("rider-policy.pdf", pdf_b, "application/pdf")},
        data={"doc_type": "policy", "process_now": "true"},
    )
    assert up_b.status_code == 201
    doc_b_id = up_b.json()["document"]["id"]

    # Inject a synthetic seed_template clause to verify real parsed_pdf clauses exclude it
    with SessionLocal() as db:
        db.add(
            PolicyClause(
                claim_id=claim_id,
                document_id=None,
                section="9.9",
                heading="Seed Waiting Period",
                text="Seed template waiting period 48 months.",
                page=1,
                clause_type="waiting_period",
                source="seed_template",
                keywords="waiting period seed",
                simple_explanation={},
            )
        )
        db.commit()

    ask_a = client.post(
        f"/api/claims/{claim_id}/policy/ask",
        headers=senior_headers,
        json={"question": "What is the room rent?", "language": "en"},
    ).json()
    assert ask_a["grounded"] is True
    assert len(ask_a["citations"]) == 1  # template answer cites only the quoted clause
    cit_a = ask_a["citations"][0]
    assert cit_a["document_id"] == doc_a_id
    assert cit_a["document_name"] == "base-policy.pdf"
    assert cit_a["source"] == "parsed_pdf"
    assert cit_a["clause_type"] in {"limit", "general", "coverage"}
    assert "5,000" in cit_a["quote"]

    ask_b = client.post(
        f"/api/claims/{claim_id}/policy/ask",
        headers=senior_headers,
        json={"question": "What is the waiting period for pre-existing diseases?", "language": "en"},
    ).json()
    assert ask_b["grounded"] is True
    cit_b = ask_b["citations"][0]
    assert cit_b["document_id"] == doc_b_id
    assert cit_b["document_name"] == "rider-policy.pdf"
    assert cit_b["source"] == "parsed_pdf"
    assert "36 month" in cit_b["quote"]

    # Legacy fallback: when no parsed_pdf clauses exist, seed_template / legacy clauses are retrieved
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        legacy_claim = Claim(
            reference="SAH-2026-9923",
            senior_id=senior.id,
            title="Legacy Policy Fallback Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(legacy_claim)
        db.flush()
        db.add(
            PolicyClause(
                claim_id=legacy_claim.id,
                document_id=None,
                section="5.1",
                heading="Legacy Waiting Period",
                text="Legacy waiting period of 24 months applies.",
                page=2,
                clause_type="waiting_period",
                source="seed_template",
                keywords="waiting period legacy",
                simple_explanation={},
            )
        )
        db.commit()
        db.refresh(legacy_claim)

        from app.services.retrieval import retrieve_policy_clauses

        legacy_res = retrieve_policy_clauses(db, legacy_claim, "What is the waiting period?")
        assert len(legacy_res) == 1
        assert legacy_res[0]["source"] == "seed_template"
        assert legacy_res[0]["document_id"] is None

        db.delete(legacy_claim)
        db.commit()


def test_cross_claim_policy_ask_isolation(client, caregiver_headers, new_claim):
    resp = client.post(
        f"/api/claims/{new_claim['id']}/policy/ask",
        headers=caregiver_headers,
        json={"question": "What is covered?", "language": "en"},
    )
    assert resp.status_code == 403


def test_sie_score_mixed_malformed_and_stable_ordering(monkeypatch):
    from app.services.retrieval import rerank_policy_results
    from app.services.sie import SIEClient

    # 1. SIEClient.score handles mixed, null, malformed, bool, NaN, and stable ties
    client_sie = SIEClient()
    client_sie.api_key = "test-key"

    def fake_post(_path, _body):
        return {
            "scores": [
                {"id": "null_score", "score": None, "rank": 2},
                {"id": "bad_str", "score": "not-a-number", "rank": 1},
                {"id": "bool_score", "score": True},
                {"id": "nan_score", "score": float("nan")},
                {"id": "neg_score", "score": -1.2},
                {"id": "tie_first", "score": 1.5},
                {"id": "tie_second", "score": 1.5},
                {"id": "top_score", "score": 2.8},
            ]
        }

    monkeypatch.setattr(client_sie, "_post", fake_post)
    parsed = client_sie.score("query", [{"id": "x", "text": "y"}])
    assert [e["id"] for e in parsed] == [
        "top_score",
        "tie_first",
        "tie_second",
        "neg_score",
        "bad_str",
        "null_score",
        "bool_score",
        "nan_score",
    ]
    assert parsed[4]["score"] is None
    assert parsed[5]["score"] is None
    assert parsed[6]["score"] is None
    assert parsed[7]["score"] is None

    # 2. rerank_policy_results sorts mixed scores, drops negative/unscored tails when top > 0
    candidates = [
        {"id": "c1", "heading": "H1", "text": "Text 1", "score": 3.0},
        {"id": "c2", "heading": "H2", "text": "Text 2", "score": 3.0},
        {"id": "c3", "heading": "H3", "text": "Text 3", "score": 2.5},
        {"id": "c4", "heading": "H4", "text": "Text 4", "score": 2.2},
    ]

    class _MixedSIE:
        is_configured = True

        def score(self, _query, _items):
            return [
                {"id": "c4", "score": None, "rank": 1},
                {"id": "c3", "score": -0.8},
                {"id": "c1", "score": 1.2},
                {"id": "c2", "score": 2.4},
            ]

    monkeypatch.setattr("app.services.retrieval.sie_client", _MixedSIE())
    reranked, method = rerank_policy_results("query", candidates, top_k=4)
    assert method == "sie_rerank"
    assert [c["id"] for c in reranked] == ["c2", "c1"]

    # 3. Rank-only results preserve rank order without fabricating rerank_score
    class _RankOnlySIE:
        is_configured = True

        def score(self, _query, _items):
            return [
                {"id": "c2", "rank": 2},
                {"id": "c1", "rank": 1},
            ]

    monkeypatch.setattr("app.services.retrieval.sie_client", _RankOnlySIE())
    reranked_rank, _ = rerank_policy_results("query", candidates)
    assert [c["id"] for c in reranked_rank] == ["c1", "c2"]
    assert all("rerank_score" not in c for c in reranked_rank)


def test_intent_boost_cannot_rescue_weak_substring_match():
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9924",
            senior_id=senior.id,
            title="Intent Gate Isolation Test",
            status="in_progress",
            stage=2,
            language="en",
            source="guided",
        )
        db.add(claim)
        db.flush()
        doc = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type="policy",
            original_filename="gate-policy.pdf",
            stored_path="gate-policy.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
            is_synthetic=False,
        )
        db.add(doc)
        db.flush()

        # Strong relevant clause (cataract + waiting + period -> high base score)
        relevant = PolicyClause(
            claim_id=claim.id,
            document_id=doc.id,
            section="5.1",
            heading="Cataract Coverage",
            text="Cataract surgery is covered after the initial period.",
            page=1,
            clause_type="coverage",
            source="parsed_pdf",
            keywords="cataract surgery covered",
            simple_explanation={},
        )
        # Weak waiting_period clause with ONLY a 0.35 substring match ("cataracts" contains "cataract")
        weak_waiting = PolicyClause(
            claim_id=claim.id,
            document_id=doc.id,
            section="5.9",
            heading="Unrelated Clause",
            text="Special riders apply to cataracts.",
            page=9,
            clause_type="waiting_period",
            source="parsed_pdf",
            keywords="riders",
            simple_explanation={},
        )
        db.add_all([relevant, weak_waiting])
        db.commit()
        db.refresh(claim)

        from app.services.retrieval import retrieve_policy_clauses

        # Query triggers waiting_period intent (+1.2), but weak_waiting only has base_score=0.35 < 1.0
        results = retrieve_policy_clauses(db, claim, "What is the waiting period for cataract?")
        assert [r["section"] for r in results] == ["5.1"]

        db.delete(claim)
        db.commit()


def test_llm_prompt_includes_document_provenance_and_conflict_guidance(monkeypatch):
    from app.services.llm import build_policy_prompt, generate_policy_answer

    clauses = [
        {
            "id": "cl-1",
            "document_id": "doc-a",
            "document_name": "base-policy.pdf",
            "clause_type": "limit",
            "section": "3.1",
            "heading": "Room Rent",
            "page": 4,
            "text": "Room rent is payable up to Rs. 5,000 per day.",
        },
        {
            "id": "cl-2",
            "document_id": "doc-b",
            "document_name": "rider-policy.pdf",
            "clause_type": "limit",
            "section": "3.1",
            "heading": "Room Rent",
            "page": 2,
            "text": "Room rent is payable up to Rs. 8,000 per day.",
        },
    ]

    prompt = build_policy_prompt("What is the room rent limit?", clauses, "en")
    assert "Document: base-policy.pdf | document_id: doc-a | clause_type: limit | Section 3.1, page 4" in prompt
    assert "Document: rider-policy.pdf | document_id: doc-b | clause_type: limit | Section 3.1, page 2" in prompt
    assert "Do not assume that the newest document is authoritative" in prompt
    assert "do not silently merge conflicting clauses" in prompt

    captured: list[str] = []

    def fake_chat(messages, **_kwargs):
        captured.append(messages[-1]["content"])
        return "base-policy.pdf states Rs. 5,000 per day while rider-policy.pdf states Rs. 8,000 per day (Section 3.1)."

    monkeypatch.setattr("app.services.llm._chat", fake_chat)
    res = generate_policy_answer("What is the room rent limit?", clauses, "en", has_policy=True)
    assert res["grounded"] is True
    assert res["provider"] == "openai"
    assert len(captured) == 1
    assert "base-policy.pdf" in captured[0] and "rider-policy.pdf" in captured[0]
