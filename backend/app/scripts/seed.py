"""Demo seed: Lakshmi Devi's reimbursement claim at Sunrise Multispeciality Hospital.

Run `python -m app.scripts.seed` to build the database, generate the fictional
documents, process them through the real extraction pipeline and write a
chronological activity timeline. `POST /api/demo/reset` performs the same reset.
"""
from __future__ import annotations

import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import (
    ActivityEvent,
    AssistantExchange,
    CaregiverPermission,
    Claim,
    ClaimPackVersion,
    Document,
    ExtractedField,
    PolicyClause,
    User,
    utcnow,
)
from app.orchestrator import orchestrator
from app.services.activity import log_event
from app.services.policy_content import POLICY_CLAUSES, POLICY_META
from app.services.storage import save_upload
from app.scripts.generate_synthetic_docs import (
    generate_all,
    generate_bank_details,
    generate_bill_1,
    generate_discharge_summary,
    generate_investigation_report,
    generate_policy,
    generate_prescription,
    generate_unreadable_bill,
)

DEMO_REFERENCE = "SAH-2026-0042"
SENIOR_EMAIL = "lakshmi.devi@example.com"
CAREGIVER_EMAIL = "ananya.rao@example.com"

MODELS_IN_DELETE_ORDER = (
    ClaimPackVersion,
    AssistantExchange,
    ExtractedField,
    PolicyClause,
    CaregiverPermission,
    ActivityEvent,
    Document,
    Claim,
    User,
)


def _clear_storage() -> None:
    root = settings.STORAGE_DIR
    for child in root.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        elif child.suffix in {".pdf", ".jpg", ".png"}:
            child.unlink(missing_ok=True)
    (root / "samples").mkdir(parents=True, exist_ok=True)
    (root / "packs").mkdir(parents=True, exist_ok=True)


def _upload_seed_document(
    db: Session,
    claim: Claim,
    actor: User,
    doc_type: str,
    path: Path,
    mime_type: str,
    at: datetime,
) -> Document:
    raw_bytes = path.read_bytes()
    stored = save_upload(claim.id, raw_bytes, path.suffix, content_type=mime_type)
    document = Document(
        claim_id=claim.id,
        uploaded_by_id=actor.id,
        uploaded_by_role="senior",
        doc_type=doc_type,
        original_filename=path.name,
        stored_path=str(stored),
        mime_type=mime_type,
        size_bytes=len(raw_bytes),
        status="uploaded",
        is_synthetic=True,
    )
    db.add(document)
    db.commit()
    log_event(
        db, claim, "document_uploaded",
        f"{actor.full_name} uploaded {path.name}.",
        actor_type="senior", actor=actor,
        message_key="activity.document_uploaded",
        metadata={"document_id": document.id, "doc_type": doc_type},
        created_at=at,
    )
    db.commit()
    return document


def _timestamp_new_events(db: Session, claim: Claim, before: set[str], at: datetime) -> None:
    events = db.scalars(select(ActivityEvent).where(ActivityEvent.claim_id == claim.id)).all()
    for event in events:
        if event.id not in before:
            event.created_at = at
    db.commit()


def _process_at(db: Session, claim: Claim, document: Document, actor: User, at: datetime) -> None:
    before = {
        event.id
        for event in db.scalars(select(ActivityEvent).where(ActivityEvent.claim_id == claim.id)).all()
    }
    orchestrator.process_document(db, claim, document, actor)
    _timestamp_new_events(db, claim, before, at)


def seed_demo(db: Session) -> dict:
    _clear_storage()
    sample_dir = settings.STORAGE_DIR / "samples"
    docs = generate_all(sample_dir)

    now = utcnow()
    start = (now - timedelta(days=1)).replace(hour=10, minute=15, second=0, microsecond=0)

    def at(minutes: int) -> datetime:
        return start + timedelta(minutes=minutes)

    senior = User(
        full_name="Lakshmi Devi",
        email=SENIOR_EMAIL,
        role="senior",
        language="en",
        phone="+91 90000 00001",
        is_demo=True,
        accessibility={"large_text": False, "high_contrast": False},
    )
    caregiver = User(
        full_name="Ananya Rao",
        email=CAREGIVER_EMAIL,
        role="caregiver",
        language="en",
        phone="+91 90000 00002",
        is_demo=True,
        accessibility={"large_text": False, "high_contrast": False},
    )
    db.add_all([senior, caregiver])
    db.commit()
    db.refresh(senior)
    db.refresh(caregiver)

    claim = Claim(
        reference=DEMO_REFERENCE,
        senior_id=senior.id,
        title="Hospital reimbursement claim — Sunrise Multispeciality Hospital",
        status="in_progress",
        stage=2,
        language="en",
        source="seed",
        claimant_name="Lakshmi Devi",
        policy_number=POLICY_META["policy_number"],
        insurer_name=POLICY_META["insurer"],
        hospital_name="Sunrise Multispeciality Hospital",
        admission_date=datetime(2026, 12, 4).date(),
        discharge_date=datetime(2026, 12, 6).date(),
        bill_number="SMC/2026/1043",
        bill_amount=84500.0,
        diagnosis="Acute gastroenteritis with dehydration",
        treatment_summary=(
            "Admitted with vomiting and dehydration. Treated with intravenous fluids, "
            "antibiotics and antiemetics. Discharged in stable condition after two days."
        ),
        intent_transcript=(
            "I was discharged from Sunrise Hospital yesterday. I need help preparing my "
            "health insurance reimbursement claim."
        ),
        confirmed_at=at(0),
        created_at=at(0),
        updated_at=at(0),
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)

    for clause in POLICY_CLAUSES:
        db.add(
            PolicyClause(
                claim_id=claim.id,
                section=clause["section"],
                heading=clause["heading"],
                text=clause["text"],
                page=clause["page"],
                keywords=clause["keywords"],
                simple_explanation=clause["simple"],
            )
        )
    db.commit()

    log_event(
        db, claim, "claim_created",
        "Lakshmi Devi created a reimbursement claim.",
        actor=senior, message_key="activity.claim_created",
        metadata={"source": "voice"}, created_at=at(0),
    )
    log_event(
        db, claim, "voice_intake",
        "Voice description recorded: \u201cI was discharged from Sunrise Hospital yesterday.\u201d",
        actor=senior, message_key="activity.voice_intake",
        metadata={"transcript": claim.intent_transcript}, created_at=at(1),
    )
    db.commit()

    order = [
        ("policy", docs["policy"], "application/pdf", 7, 8),
        ("discharge_summary", docs["discharge_summary"], "application/pdf", 10, 11),
        ("hospital_bill", docs["hospital_bill"], "application/pdf", 13, 14),
        ("hospital_bill", docs["hospital_bill_second"], "application/pdf", 15, 16),
        ("hospital_bill", docs["hospital_bill_unreadable"], "image/jpeg", 18, 19),
        ("prescription", docs["prescription"], "application/pdf", 21, 22),
        ("investigation_report", docs["investigation_report"], "application/pdf", 24, 25),
    ]
    for doc_type, path, mime, upload_at, process_at in order:
        document = _upload_seed_document(db, claim, senior, doc_type, path, mime, at(upload_at))
        db.refresh(claim)
        _process_at(db, claim, document, senior, at(process_at))

    db.refresh(claim)

    link = CaregiverPermission(
        claim_id=claim.id,
        caregiver_id=caregiver.id,
        invited_name=caregiver.full_name,
        invited_email=caregiver.email,
        relationship_label="Daughter",
        status="active",
        permissions=[
            "view_progress",
            "view_documents",
            "upload_documents",
            "view_policy_explanations",
            "update_claim_information",
        ],
        otp_code=None,
        consent_given_at=at(37),
        invited_by_id=senior.id,
        created_at=at(30),
        updated_at=at(37),
    )
    db.add(link)
    db.commit()

    log_event(
        db, claim, "caregiver_invited",
        "Lakshmi Devi invited Ananya Rao (Daughter) to help with the claim.",
        actor=senior, message_key="activity.caregiver_invited",
        metadata={"invited_email": caregiver.email, "permissions": link.permissions},
        created_at=at(30),
    )
    log_event(
        db, claim, "caregiver_approved",
        "Lakshmi Devi approved Ananya Rao's access after verifying the code.",
        actor=senior, message_key="activity.caregiver_approved",
        metadata={"caregiver_email": caregiver.email, "permissions": link.permissions},
        created_at=at(37),
    )
    db.commit()

    db.refresh(claim)
    orchestrator.recalculate(db, claim)
    db.refresh(claim)

    readiness = orchestrator.calculate_claim_readiness(db, claim)
    return {
        "senior": {"id": senior.id, "email": senior.email, "name": senior.full_name},
        "caregiver": {"id": caregiver.id, "email": caregiver.email, "name": caregiver.full_name},
        "claim": {
            "id": claim.id,
            "reference": claim.reference,
            "stage": claim.stage,
            "status": claim.status,
            "readiness_score": readiness["score"],
        },
        "documents": len(claim.documents),
        "sample_documents": {name: str(path) for name, path in docs.items()},
    }


def seed_personal_claim(db: Session, senior: User, language: str = "en") -> Claim:
    """Give a newly signed-in person their own prefilled demonstration claim.

    A Google account signs in for the first time and immediately has a complete,
    realistic case to explore: the same fictional hospital stay and documents as
    the seeded demo, but owned by them and with its own claim reference.
    """
    sample_dir = settings.STORAGE_DIR / "samples"
    docs = generate_all(sample_dir)

    existing = set(db.scalars(select(Claim.reference)).all())
    year = utcnow().year
    index = len(existing) + 1
    reference = f"SAH-{year}-{index:04d}"
    while reference in existing:
        index += 1
        reference = f"SAH-{year}-{index:04d}"

    claim = Claim(
        reference=reference,
        senior_id=senior.id,
        title="Hospital reimbursement claim — Sunrise Multispeciality Hospital",
        status="in_progress",
        stage=2,
        language=language or senior.language,
        source="seed",
        claimant_name=senior.full_name,
        policy_number=POLICY_META["policy_number"],
        insurer_name=POLICY_META["insurer"],
        hospital_name="Sunrise Multispeciality Hospital",
        admission_date=datetime(2026, 12, 4).date(),
        discharge_date=datetime(2026, 12, 6).date(),
        bill_number="SMC/2026/1043",
        bill_amount=84500.0,
        diagnosis="Acute gastroenteritis with dehydration",
        treatment_summary=(
            "Admitted with vomiting and dehydration. Treated with intravenous fluids, "
            "antibiotics and antiemetics. Discharged in stable condition after two days."
        ),
        intent_transcript=(
            "I was discharged from Sunrise Hospital yesterday. I need help preparing my "
            "health insurance reimbursement claim."
        ),
        confirmed_at=utcnow(),
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)

    for clause in POLICY_CLAUSES:
        db.add(
            PolicyClause(
                claim_id=claim.id,
                section=clause["section"],
                heading=clause["heading"],
                text=clause["text"],
                page=clause["page"],
                keywords=clause["keywords"],
                simple_explanation=clause["simple"],
            )
        )
    db.commit()

    log_event(
        db, claim, "claim_created",
        f"{senior.full_name} created a reimbursement claim.",
        actor=senior, message_key="activity.claim_created",
        metadata={"source": "seed", "language": claim.language},
    )
    db.commit()

    uploads = [
        ("policy", docs["policy"], "application/pdf"),
        ("discharge_summary", docs["discharge_summary"], "application/pdf"),
        ("hospital_bill", docs["hospital_bill"], "application/pdf"),
        ("hospital_bill", docs["hospital_bill_second"], "application/pdf"),
        ("hospital_bill", docs["hospital_bill_unreadable"], "image/jpeg"),
        ("prescription", docs["prescription"], "application/pdf"),
        ("investigation_report", docs["investigation_report"], "application/pdf"),
    ]
    for doc_type, path, mime in uploads:
        raw_bytes = path.read_bytes()
        stored = save_upload(claim.id, raw_bytes, path.suffix, content_type=mime)
        document = Document(
            claim_id=claim.id,
            uploaded_by_id=senior.id,
            uploaded_by_role="senior",
            doc_type=doc_type,
            original_filename=path.name,
            stored_path=str(stored),
            mime_type=mime,
            size_bytes=len(raw_bytes),
            status="uploaded",
            is_synthetic=True,
        )
        db.add(document)
        db.commit()
        db.refresh(document)
        orchestrator.process_document(db, claim, document, senior)
        db.refresh(claim)

    orchestrator.recalculate(db, claim)
    db.refresh(claim)
    return claim


def reset_demo(db: Session) -> dict:
    Base.metadata.create_all(bind=engine)
    for model in MODELS_IN_DELETE_ORDER:
        db.execute(delete(model))
    db.commit()
    return seed_demo(db)


SAMPLE_FILE_FOR_DOCUMENT = {
    "insurance_policy.pdf": "policy",
    "discharge_summary.pdf": "discharge_summary",
    "hospital_bill_1042.pdf": "hospital_bill",
    "hospital_bill_1043.pdf": "hospital_bill_second",
    "hospital_bill_1041_photo.jpg": "hospital_bill_unreadable",
    "prescription.pdf": "prescription",
    "investigation_report.pdf": "investigation_report",
    "bank_details.pdf": "bank_details",
}


def restore_missing_documents(db: Session) -> int:
    """Recreate generated demo files lost with an ephemeral deployment disk.

    Render's free web services lose their local filesystem on every restart.
    The database rows survive in Postgres, so the known synthetic documents are
    regenerated in place without touching claims or extraction results.
    """
    documents = db.scalars(select(Document).where(Document.is_synthetic.is_(True))).all()
    missing = [
        document
        for document in documents
        if not document.stored_path.startswith(("http://", "https://"))
        and not Path(document.stored_path).exists()
    ]
    if not missing:
        return 0

    samples = generate_all(settings.STORAGE_DIR / "samples")
    restored = 0
    for document in missing:
        sample_key = SAMPLE_FILE_FOR_DOCUMENT.get(document.original_filename)
        if sample_key is None:
            continue
        target = Path(document.stored_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(samples[sample_key].read_bytes())
        restored += 1
    return restored


def ensure_seeded(db: Session) -> bool:
    if db.scalar(select(User).limit(1)):
        return False
    seed_demo(db)
    return True


if __name__ == "__main__":  # pragma: no cover
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        result = reset_demo(session)
        print("Seeded Sahaara demo:")
        print(f"  claim     : {result['claim']['reference']} (stage {result['claim']['stage']})")
        print(f"  readiness : {result['claim']['readiness_score']}/100")
        print(f"  senior    : {result['senior']['email']}")
        print(f"  caregiver : {result['caregiver']['email']}")
        print(f"  documents : {result['documents']}")
