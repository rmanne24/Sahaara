"""Offline unit and integration tests for P2.1 SIE extraction & cross-document consistency."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Claim, Document, ExtractedField, User
from app.orchestrator import orchestrator
from app.services.extraction import _word_windows, detect_entities_with_sie
from app.services.readiness import evaluate_claim


class _FakeSIE:
    def __init__(self, handler, configured: bool = True) -> None:
        self.is_configured = configured
        self._handler = handler
        self.calls: list[str] = []

    def extract_entities(self, text: str, labels: list[str]):  # noqa: ARG002
        self.calls.append(text)
        return self._handler(text)


def test_word_windows_respects_size_and_overlap():
    words = [f"w{i}" for i in range(250)]
    windows = _word_windows(" ".join(words), window_words=180, overlap_words=30)
    assert len(windows) == 2
    assert len(windows[0].split()) == 180
    # Overlap of 30 words means window[1] starts at index 150 (w150)
    assert windows[1].split()[0] == "w150"


def test_sie_page_level_and_multi_window_dedup_with_quote_grounding():
    filler_before = " ".join(f"note{i}" for i in range(160))
    overlap_line = "Admitted On: 04 Dec 2026"
    filler_after = " ".join(f"item{i}" for i in range(60))
    page1 = "Hospital Name: Sunrise Care Clinic\n" + filler_before + "\n" + overlap_line + "\n" + filler_after
    page2 = "Patient Name: Lakshmi Devi\nGrand Total: Rs. 84,500"

    def handler(window_text: str):
        out = []
        if "04 Dec 2026" in window_text:
            out.append({"label": "date", "text": "04 Dec 2026", "score": 0.78})
        if "Lakshmi Devi" in window_text:
            out.append({"label": "person", "text": "Lakshmi Devi", "score": 0.81})
        if "84,500" in window_text:
            out.append({"label": "money", "text": "84,500", "score": 0.77})
        return out

    fake = _FakeSIE(handler)
    results = detect_entities_with_sie(f"{page1}\n{page2}", fake, pages=[page1, page2], doc_type="hospital_bill")

    # Multi-window on page 1 + single window on page 2 -> 3 SIE calls
    assert len(fake.calls) == 3

    by_field = {r["field_name"]: r for r in results}
    # Overlap duplicate for admission_date on page 1 is deduplicated to 1 entry
    assert [r["field_name"] for r in results].count("admission_date") == 1
    assert by_field["admission_date"]["value"] == "2026-12-04"
    assert by_field["admission_date"]["source_page"] == 1
    assert by_field["admission_date"]["source_quote"] == "Admitted On: 04 Dec 2026"

    assert by_field["claimant_name"]["value"] == "Lakshmi Devi"
    assert by_field["claimant_name"]["source_page"] == 2
    assert by_field["claimant_name"]["source_quote"] == "Patient Name: Lakshmi Devi"

    assert by_field["bill_amount"]["value"] == "84500.00"
    assert by_field["bill_amount"]["source_page"] == 2
    assert by_field["bill_amount"]["source_quote"] == "Grand Total: Rs. 84,500"


def test_sie_rejects_hallucinated_and_unlabelled_date_money_entities():
    page = (
        "Date of Birth: 14 May 1958\n"
        "Sum Insured: Rs. 5,00,000\n"
        "Room Rent Subtotal: Rs. 12,000\n"
        "Attending Doctor: Dr. Ramesh Kumar\n"
    )

    def handler(_window: str):
        return [
            {"label": "date", "text": "14 May 1958", "score": 0.9},
            {"label": "money", "text": "5,00,000", "score": 0.9},
            {"label": "money", "text": "12,000", "score": 0.9},
            {"label": "person", "text": "Dr. Ramesh Kumar", "score": 0.9},
            {"label": "person", "text": "Hallucinated Person", "score": 0.95},
        ]

    fake = _FakeSIE(handler)
    results = detect_entities_with_sie(page, fake, pages=[page], doc_type="hospital_bill")
    assert results == []


def test_sie_excludes_bank_details_and_strips_ifsc_lines():
    bank_text = "Account Number: 123456789012\nIFSC Code: HDFC0001234\nPatient Name: Lakshmi Devi"
    fake = _FakeSIE(lambda _w: [{"label": "person", "text": "Lakshmi Devi", "score": 0.8}])

    # Full exclusion for bank_details doc_type
    assert detect_entities_with_sie(bank_text, fake, pages=[bank_text], doc_type="bank_details") == []
    assert fake.calls == []

    # Line-level redaction for other doc types
    results = detect_entities_with_sie(bank_text, fake, pages=[bank_text], doc_type="hospital_bill")
    assert len(fake.calls) == 1
    assert "123456789012" not in fake.calls[0]
    assert "HDFC0001234" not in fake.calls[0]
    assert len(results) == 1
    assert results[0]["field_name"] == "claimant_name"


def test_orchestrator_preserves_confirmed_and_higher_confidence_rule_fields(monkeypatch):
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9901",
            senior_id=senior.id,
            title="Test SIE Preservation",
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
            doc_type="discharge_summary",
            original_filename="discharge.pdf",
            stored_path="discharge.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
        )
        db.add(doc)
        db.flush()

        confirmed = ExtractedField(
            claim_id=claim.id,
            document_id=doc.id,
            field_name="claimant_name",
            value="Confirmed Lakshmi Devi",
            confidence=0.95,
            source_page=1,
            source_quote="Patient Name: Confirmed Lakshmi Devi",
            status="confirmed",
            extractor="manual",
        )
        db.add(confirmed)
        db.commit()
        db.refresh(doc)

        fake = _FakeSIE(
            lambda _w: [
                {"label": "person", "text": "Other Name", "score": 0.85},
                {"label": "date", "text": "04 Dec 2026", "score": 0.80},
            ]
        )
        monkeypatch.setattr("app.orchestrator.sie_client", fake)

        page = "Patient Name: Other Name\nDate of Admission: 04 Dec 2026"
        created = orchestrator.extract_claim_information(db, claim, doc, page, [page])
        by_name = {f.field_name: f for f in created}

        # Confirmed field is never overwritten
        assert "claimant_name" not in by_name
        # Rule-based admission_date (0.93) beats SIE (0.80)
        assert by_name["admission_date"].extractor == "rule_based"
        assert by_name["admission_date"].value == "2026-12-04"

        db.delete(claim)
        db.commit()


def test_sie_unavailable_and_http_failure_fall_back_to_deterministic(monkeypatch):
    # Unavailable
    unavailable = _FakeSIE(lambda _w: None, configured=False)
    assert detect_entities_with_sie("Patient Name: Lakshmi Devi", unavailable) == []

    # HTTP failure returning None
    failing = _FakeSIE(lambda _w: None, configured=True)
    assert detect_entities_with_sie("Patient Name: Lakshmi Devi", failing) == []


def _make_claim_with_fields(field_specs: list[tuple[str, str, str]]) -> Claim:
    """Build an in-memory Claim + Documents + ExtractedFields for readiness unit tests."""
    docs: dict[str, SimpleNamespace] = {}
    fields: list[SimpleNamespace] = []
    for doc_name, field_name, value in field_specs:
        if doc_name not in docs:
            docs[doc_name] = SimpleNamespace(
                id=f"doc-{len(docs) + 1}",
                doc_type="hospital_bill" if "bill" in doc_name else "discharge_summary",
                original_filename=doc_name,
                status="processed",
                quality="good",
            )
        doc = docs[doc_name]
        f = SimpleNamespace(
            claim_id="claim-test",
            document_id=doc.id,
            field_name=field_name,
            value=value,
            confidence=0.9,
            source_page=1,
            source_quote=f"{field_name}: {value}",
            status="extracted",
            extractor="rule_based",
            document=doc,
        )
        fields.append(f)

    return SimpleNamespace(
        id="claim-test",
        documents=list(docs.values()),
        fields=fields,
        packs=[],
        caregiver_links=[],
        claimant_name=None,
        policy_number=None,
        hospital_name=None,
        admission_date=None,
        discharge_date=None,
        bill_amount=None,
    )


def test_consistency_flags_name_hospital_policy_and_date_order_conflicts():
    claim = _make_claim_with_fields(
        [
            ("discharge.pdf", "claimant_name", "Lakshmi Devi"),
            ("bill.pdf", "claimant_name", "Ramesh Rao"),
            ("discharge.pdf", "hospital_name", "Sunrise Multispeciality Hospital"),
            ("bill.pdf", "hospital_name", "Apollo Care Hospital"),
            ("policy.pdf", "policy_number", "SUN-2024-887231"),
            ("bill.pdf", "policy_number", "SUN-2024-999999"),
            ("discharge.pdf", "admission_date", "2026-12-10"),
            ("discharge.pdf", "discharge_date", "2026-12-06"),
            ("bill.pdf", "bill_date", "2026-12-01"),
        ]
    )

    result = evaluate_claim(None, claim)  # type: ignore[arg-type]
    conflict_fields = {c["field"] for c in result["conflicts"]}
    issue_codes = {i["code"] for i in result["issues"]}

    assert {"claimant_name", "hospital_name", "policy_number", "stay_date_order"} <= conflict_fields
    assert {
        "conflicting_claimant_names",
        "conflicting_hospital_names",
        "conflicting_policy_numbers",
        "invalid_stay_dates",
        "bill_date_before_admission",
    } <= issue_codes


def test_consistency_normalises_harmless_formatting_differences():
    claim = _make_claim_with_fields(
        [
            ("discharge.pdf", "claimant_name", "Mrs. Lakshmi  Devi"),
            ("bill.pdf", "claimant_name", "lakshmi devi"),
            ("discharge.pdf", "hospital_name", "Sunrise Multispeciality & Care Hospital"),
            ("bill.pdf", "hospital_name", "sunrise multispeciality and care hospital"),
            ("policy.pdf", "policy_number", "SUN-2024-887231"),
            ("bill.pdf", "policy_number", "sun 2024/887231"),
            ("discharge.pdf", "admission_date", "2026-12-04"),
            ("discharge.pdf", "discharge_date", "2026-12-06"),
            ("bill.pdf", "bill_date", "2026-12-06"),
            ("bill.pdf", "bill_amount", "84500.00"),
            ("receipt.pdf", "bill_amount", "84500"),
        ]
    )

    result = evaluate_claim(None, claim)  # type: ignore[arg-type]
    assert result["conflicts"] == []
    issue_codes = {i["code"] for i in result["issues"]}
    assert "invalid_stay_dates" not in issue_codes
    assert "bill_date_before_admission" not in issue_codes
    assert "bill_date_far_after_discharge" not in issue_codes


def test_single_document_multiple_hospital_candidates_not_cross_document_conflict():
    doc = SimpleNamespace(
        id="doc-1",
        doc_type="discharge_summary",
        original_filename="discharge.pdf",
        status="processed",
        quality="good",
    )
    fields = [
        SimpleNamespace(
            claim_id="claim-test",
            document_id="doc-1",
            field_name="hospital_name",
            value="Sunrise Multispeciality Hospital",
            confidence=0.9,
            source_page=1,
            source_quote="Hospital: Sunrise Multispeciality Hospital",
            status="extracted",
            extractor="rule_based",
            document=doc,
        ),
        SimpleNamespace(
            claim_id="claim-test",
            document_id="doc-1",
            field_name="hospital_name",
            value="Sunrise Clinic",
            confidence=0.75,
            source_page=1,
            source_quote="Clinic: Sunrise Clinic",
            status="extracted",
            extractor="sie_gliner",
            document=doc,
        ),
    ]
    claim = SimpleNamespace(
        id="claim-test",
        documents=[doc],
        fields=fields,
        packs=[],
        caregiver_links=[],
        claimant_name=None,
        policy_number=None,
        hospital_name=None,
        admission_date=None,
        discharge_date=None,
        bill_amount=None,
    )
    result = evaluate_claim(None, claim)  # type: ignore[arg-type]
    assert result["conflicts"] == []


def test_reprocessing_preserves_confirmed_and_rejected_and_replaces_stale(monkeypatch):
    with SessionLocal() as db:
        senior = db.scalar(select(User).where(User.role == "senior"))
        claim = Claim(
            reference="SAH-2026-9902",
            senior_id=senior.id,
            title="Test Reprocessing",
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
            doc_type="hospital_bill",
            original_filename="bill.pdf",
            stored_path="bill.pdf",
            mime_type="application/pdf",
            status="processed",
            quality="good",
        )
        db.add(doc)
        db.flush()

        db.add_all(
            [
                ExtractedField(
                    claim_id=claim.id,
                    document_id=doc.id,
                    field_name="claimant_name",
                    value="Confirmed Lakshmi",
                    confidence=0.95,
                    source_page=1,
                    source_quote="Patient Name: Confirmed Lakshmi",
                    status="confirmed",
                    extractor="manual",
                ),
                ExtractedField(
                    claim_id=claim.id,
                    document_id=doc.id,
                    field_name="bill_amount",
                    value="99999.00",
                    confidence=0.88,
                    source_page=1,
                    source_quote="Total Amount: 99999",
                    status="rejected",
                    extractor="rule_based",
                ),
                ExtractedField(
                    claim_id=claim.id,
                    document_id=doc.id,
                    field_name="bill_number",
                    value="OLD/100",
                    confidence=0.85,
                    source_page=1,
                    source_quote="Bill No: OLD/100",
                    status="extracted",
                    extractor="rule_based",
                ),
            ]
        )
        db.commit()
        db.refresh(doc)

        fake = _FakeSIE(
            lambda _w: [
                {"label": "money", "text": "84,500", "score": 0.80},
                {"label": "person", "text": "Other Name", "score": 0.80},
            ]
        )
        monkeypatch.setattr("app.orchestrator.sie_client", fake)

        page = "Patient Name: Other Name\nBill No: NEW/200\nGrand Total: Rs. 84,500"
        orchestrator.extract_claim_information(db, claim, doc, page, [page])
        db.commit()
        db.refresh(doc)
        # Reprocess a second time
        orchestrator.extract_claim_information(db, claim, doc, page, [page])
        db.commit()
        db.refresh(doc)

        by_name: dict[str, list[ExtractedField]] = {}
        for f in doc.fields:
            by_name.setdefault(f.field_name, []).append(f)

        assert len(by_name["claimant_name"]) == 1
        assert by_name["claimant_name"][0].status == "confirmed"
        assert by_name["claimant_name"][0].value == "Confirmed Lakshmi"

        assert len(by_name["bill_amount"]) == 1
        assert by_name["bill_amount"][0].status == "rejected"
        assert by_name["bill_amount"][0].value == "99999.00"

        assert len(by_name["bill_number"]) == 1
        assert by_name["bill_number"][0].value == "NEW/200"

        db.delete(claim)
        db.commit()


def test_bill_date_warnings_and_confirmed_suppression():
    doc = SimpleNamespace(
        id="doc-1",
        doc_type="hospital_bill",
        original_filename="bill.pdf",
        status="processed",
        quality="good",
    )

    def _run(bill_date: str, status: str):
        fields = [
            SimpleNamespace(
                claim_id="c1",
                document_id="doc-1",
                field_name="admission_date",
                value="2026-12-04",
                confidence=0.93,
                source_page=1,
                source_quote="Admission: 04 Dec 2026",
                status="confirmed",
                extractor="rule_based",
                document=doc,
            ),
            SimpleNamespace(
                claim_id="c1",
                document_id="doc-1",
                field_name="discharge_date",
                value="2026-12-06",
                confidence=0.93,
                source_page=1,
                source_quote="Discharge: 06 Dec 2026",
                status="confirmed",
                extractor="rule_based",
                document=doc,
            ),
            SimpleNamespace(
                claim_id="c1",
                document_id="doc-1",
                field_name="bill_date",
                value=bill_date,
                confidence=0.9,
                source_page=1,
                source_quote=f"Bill Date: {bill_date}",
                status=status,
                extractor="rule_based",
                document=doc,
            ),
        ]
        claim = SimpleNamespace(
            id="c1",
            documents=[doc],
            fields=fields,
            packs=[],
            caregiver_links=[],
            claimant_name=None,
            policy_number=None,
            hospital_name=None,
            admission_date=None,
            discharge_date=None,
            bill_amount=None,
        )
        return evaluate_claim(None, claim)  # type: ignore[arg-type]

    early = _run("2026-12-01", "extracted")
    early_issue = next(i for i in early["issues"] if i["code"] == "bill_date_before_admission")
    assert early_issue["severity"] == "attention"

    delayed = _run("2027-04-01", "extracted")
    delayed_issue = next(i for i in delayed["issues"] if i["code"] == "bill_date_far_after_discharge")
    assert delayed_issue["severity"] == "attention"

    early_confirmed = _run("2026-12-01", "confirmed")
    assert "bill_date_before_admission" not in {i["code"] for i in early_confirmed["issues"]}

    delayed_confirmed = _run("2027-04-01", "confirmed")
    assert "bill_date_far_after_discharge" not in {i["code"] for i in delayed_confirmed["issues"]}


def test_stronger_bank_redaction_preserves_invoice_and_medical_lines():
    text = (
        "Patient Name: Lakshmi Devi\n"
        "Bill No: SMC/2026/1043\n"
        "Bank Details:\n"
        "123456789012\n"
        "hdfc0001234\n"
        "A/C: 987654321098\n"
        "NEFT Ref: 112233445566\n"
        "RTGS / UPI ID: lakshmi@upi\n"
        "Grand Total: Rs. 84,500"
    )
    fake = _FakeSIE(
        lambda _w: [
            {"label": "person", "text": "Lakshmi Devi", "score": 0.8},
            {"label": "money", "text": "84,500", "score": 0.8},
        ]
    )

    for doc_type in ("hospital_bill", "discharge_summary"):
        fake.calls.clear()
        results = detect_entities_with_sie(text, fake, pages=[text], doc_type=doc_type)
        assert len(fake.calls) == 1
        sent = fake.calls[0]
        assert "123456789012" not in sent
        assert "hdfc0001234" not in sent
        assert "987654321098" not in sent
        assert "112233445566" not in sent
        assert "lakshmi@upi" not in sent
        assert "SMC/2026/1043" in sent
        assert "Patient Name: Lakshmi Devi" in sent
        assert {r["field_name"] for r in results} == {"claimant_name", "bill_amount"}


def test_low_confidence_candidate_does_not_hard_conflict_with_confirmed_value():
    doc1 = SimpleNamespace(
        id="doc-1",
        doc_type="discharge_summary",
        original_filename="discharge.pdf",
        status="processed",
        quality="good",
    )
    doc2 = SimpleNamespace(
        id="doc-2",
        doc_type="hospital_bill",
        original_filename="bill.pdf",
        status="processed",
        quality="low",
    )
    fields = [
        SimpleNamespace(
            claim_id="c1",
            document_id="doc-1",
            field_name="hospital_name",
            value="Sunrise Multispeciality Hospital",
            confidence=0.95,
            source_page=1,
            source_quote="Hospital Name: Sunrise Multispeciality Hospital",
            status="confirmed",
            extractor="rule_based",
            document=doc1,
        ),
        SimpleNamespace(
            claim_id="c1",
            document_id="doc-2",
            field_name="hospital_name",
            value="Apollo Care Hospital",
            confidence=0.55,
            source_page=1,
            source_quote="Hospital: Apollo Care Hospital",
            status="needs_verification",
            extractor="sie_gliner",
            document=doc2,
        ),
    ]
    claim = SimpleNamespace(
        id="c1",
        documents=[doc1, doc2],
        fields=fields,
        packs=[],
        caregiver_links=[],
        claimant_name=None,
        policy_number=None,
        hospital_name=None,
        admission_date=None,
        discharge_date=None,
        bill_amount=None,
    )
    result = evaluate_claim(None, claim)  # type: ignore[arg-type]
    assert result["conflicts"] == []
    assert any(i["code"] == "low_confidence_field" and i["severity"] == "attention" for i in result["issues"])
    assert len(result["unverified_fields"]) == 1
