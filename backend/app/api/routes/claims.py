from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import Claim, ExtractedField, User
from app.orchestrator import orchestrator
from app.schemas import ClaimCreateRequest, ClaimUpdateRequest, FieldConfirmRequest
from app.serializers import activity_dict, caregiver_dict, claim_dict, document_dict, field_dict
from app.services.activity import log_event
from app.services.permissions import caregiver_access_level, claim_for_user, claims_for_user
from app.services.readiness import REQUIRED_FIELDS

router = APIRouter(tags=["claims"])

CONFLICT_FIELDS = {"admission_date", "discharge_date", "bill_amount"}


def _full_claim(db: Session, claim: Claim, user: User) -> dict:
    readiness = orchestrator.calculate_claim_readiness(db, claim)
    from app.services.next_action import derive_next_action

    overview = claim_dict(
        claim,
        readiness=readiness,
        next_action=derive_next_action(db, claim, readiness),
        access=caregiver_access_level(db, claim, user),
        include_documents=False,
    )
    overview["documents"] = [document_dict(d) for d in claim.documents]
    overview["fields"] = [field_dict(f) for f in claim.fields]
    overview["caregivers"] = [caregiver_dict(c) for c in claim.caregiver_links]
    return overview


@router.post("/claims", status_code=201)
def create_claim(
    payload: ClaimCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.role != "senior":
        raise HTTPException(status_code=403, detail="Only the senior can start their own claim.")
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Please confirm the details before the claim is created.",
        )
    if not any(
        [payload.transcript, payload.hospital_name, payload.admission_date, payload.discharge_date]
    ):
        raise HTTPException(
            status_code=400,
            detail="Tell us at least the hospital name or the hospital dates first.",
        )
    claim = orchestrator.create_claim_case(
        db,
        user,
        language=payload.language,
        transcript=payload.transcript,
        claimant_name=payload.claimant_name,
        hospital_name=payload.hospital_name,
        admission_date=payload.admission_date,
        discharge_date=payload.discharge_date,
        bill_amount=payload.bill_amount,
        policy_number=payload.policy_number,
        treatment_summary=payload.treatment_summary,
        source=payload.source,
        confirmed=True,
    )
    db.refresh(claim)
    return _full_claim(db, claim, user)


@router.get("/claims")
def list_claims(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from app.services.next_action import derive_next_action

    claims = claims_for_user(db, user)
    payload = []
    for claim in claims:
        readiness = orchestrator.calculate_claim_readiness(db, claim)
        payload.append(
            claim_dict(
                claim,
                readiness=readiness,
                next_action=derive_next_action(db, claim, readiness),
                access=caregiver_access_level(db, claim, user),
            )
        )
    return {"claims": payload}


@router.get("/claims/{claim_id}")
def get_claim(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    return _full_claim(db, claim, user)


@router.patch("/claims/{claim_id}")
def update_claim(
    claim_id: str,
    payload: ClaimUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "update_claim_information")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nothing to update.")
    for key, value in changes.items():
        setattr(claim, key, value)
        if key in CONFLICT_FIELDS:
            target = value.isoformat() if hasattr(value, "isoformat") else (
                f"{value:.2f}" if isinstance(value, float) else str(value)
            )
            for field in claim.fields:
                if field.field_name != key:
                    continue
                if str(field.value) == target:
                    field.status = "confirmed"
                else:
                    field.status = "rejected"
    log_event(
        db, claim, "claim_updated",
        f"{user.full_name} updated the claim details.",
        actor=user, message_key="activity.claim_updated",
        metadata={"fields": list(changes.keys())},
    )
    db.commit()
    orchestrator.recalculate(db, claim)
    db.refresh(claim)
    return _full_claim(db, claim, user)


@router.get("/claims/{claim_id}/readiness")
def claim_readiness(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    return orchestrator.calculate_claim_readiness(db, claim)


@router.post("/claims/{claim_id}/fields/{field_id}/confirm")
def confirm_field(
    claim_id: str,
    field_id: str,
    payload: FieldConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "update_claim_information")
    field = db.get(ExtractedField, field_id)
    if not field or field.claim_id != claim.id:
        raise HTTPException(status_code=404, detail="That detail was not found on this claim.")
    if payload.value:
        field.value = payload.value[:500]
    field.status = "confirmed" if payload.confirm else "rejected"
    log_event(
        db, claim, "field_confirmed",
        f"{user.full_name} confirmed the {field.field_name.replace('_', ' ')}.",
        actor=user, message_key="activity.field_confirmed",
        metadata={"field": field.field_name, "value": field.value, "status": field.status},
    )
    db.commit()
    orchestrator.recalculate(db, claim)
    db.refresh(claim)
    return _full_claim(db, claim, user)


@router.get("/claims/{claim_id}/activity")
def claim_activity(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    events = sorted(claim.activity, key=lambda e: e.created_at)
    return {"claim_id": claim.id, "events": [activity_dict(e) for e in events]}


@router.get("/claims/{claim_id}/next-action")
def claim_next_action(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    from app.services.next_action import derive_next_action

    readiness = orchestrator.calculate_claim_readiness(db, claim)
    return derive_next_action(db, claim, readiness)


@router.get("/claims/{claim_id}/fields")
def claim_fields(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    return {
        "fields": [field_dict(f) for f in claim.fields],
        "required": list(REQUIRED_FIELDS.keys()),
    }
