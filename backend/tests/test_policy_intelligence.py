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
