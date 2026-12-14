from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import CaregiverPermission, User, utcnow
from app.schemas import ApproveCaregiverRequest, InviteCaregiverRequest, PermissionUpdateRequest
from app.serializers import caregiver_dict, claim_dict
from app.services.activity import log_event
from app.services.permissions import (
    ALL_SCOPES,
    PERMISSION_SCOPES,
    claim_for_user,
    require_owner,
)
from app.services.sie import sie_client
from app.orchestrator import orchestrator

router = APIRouter(tags=["caregivers"])


@router.get("/permissions/scopes")
def permission_scopes() -> dict:
    """Public description of the permission model used by the consent screens."""
    return {
        "scopes": [
            {"key": key, **meta} for key, meta in PERMISSION_SCOPES.items()
        ],
        "all_scopes": list(ALL_SCOPES),
    }


@router.post("/claims/{claim_id}/caregivers/invite", status_code=201)
def invite_caregiver(
    claim_id: str,
    payload: InviteCaregiverRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    require_owner(claim, user)
    if not payload.consent:
        raise HTTPException(
            status_code=400,
            detail="The senior must confirm consent before anyone is invited.",
        )
    unknown = [p for p in payload.permissions if p not in PERMISSION_SCOPES]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown permissions: {', '.join(unknown)}")
    if not payload.permissions:
        raise HTTPException(status_code=400, detail="Choose at least one permission to share.")
    if user.email.lower() == str(payload.email).lower():
        raise HTTPException(status_code=400, detail="You cannot invite yourself.")

    existing = db.scalar(
        select(CaregiverPermission).where(
            CaregiverPermission.claim_id == claim.id,
            CaregiverPermission.invited_email == str(payload.email),
        )
    )
    otp = f"{secrets.randbelow(900000) + 100000}"
    if existing and existing.status != "revoked":
        existing.permissions = payload.permissions
        existing.otp_code = otp
        existing.status = "pending"
        existing.invited_name = payload.name
        existing.relationship_label = payload.relationship_label
        link = existing
    else:
        link = CaregiverPermission(
            claim_id=claim.id,
            invited_name=payload.name,
            invited_email=str(payload.email),
            relationship_label=payload.relationship_label,
            permissions=payload.permissions,
            status="pending",
            otp_code=otp,
            invited_by_id=user.id,
        )
        db.add(link)

    log_event(
        db, claim, "caregiver_invited",
        f"{user.full_name} invited {payload.name} to help with the claim.",
        actor=user, message_key="activity.caregiver_invited",
        metadata={
            "invited_email": str(payload.email),
            "permissions": payload.permissions,
            "consent": True,
        },
    )
    db.commit()
    db.refresh(link)
    result = caregiver_dict(link)
    # Demo OTP is returned so the flow can be completed without an email provider.
    result["demo_otp"] = otp
    result["delivery"] = "demo"
    result["delivery_note"] = (
        "Email delivery is not configured, so the verification code is shown here for the demo."
    )
    result["sie_configured"] = sie_client.is_configured
    return result


@router.get("/claims/{claim_id}/caregivers")
def list_caregivers(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    links = [caregiver_dict(link) for link in claim.caregiver_links]
    if claim.senior_id == user.id:
        for link, model in zip(links, claim.caregiver_links, strict=False):
            link["demo_otp"] = model.otp_code if model.status == "pending" else None
    return {"caregivers": links, "claim_reference": claim.reference}


@router.post("/caregivers/{caregiver_id}/approve")
def approve_caregiver(
    caregiver_id: str,
    payload: ApproveCaregiverRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    link = db.get(CaregiverPermission, caregiver_id)
    if not link:
        raise HTTPException(status_code=404, detail="Invitation not found")
    claim = claim_for_user(db, link.claim_id, user, "view_progress")
    require_owner(claim, user)
    if link.otp_code and payload.otp.strip() != link.otp_code:
        raise HTTPException(status_code=400, detail="That verification code is not correct.")
    if link.status == "revoked":
        raise HTTPException(status_code=400, detail="This invitation was revoked. Send a new one.")

    caregiver = db.scalar(select(User).where(User.email == link.invited_email))
    if caregiver and caregiver.role != "caregiver":
        raise HTTPException(
            status_code=409,
            detail="This email belongs to an existing senior account and cannot be used as a caregiver.",
        )
    if not caregiver:
        caregiver = User(
            full_name=link.invited_name,
            email=link.invited_email,
            role="caregiver",
            language=claim.language,
            is_demo=False,
        )
        db.add(caregiver)
        db.flush()
    link.caregiver_id = caregiver.id
    link.status = "active"
    link.otp_code = None
    link.consent_given_at = utcnow()
    log_event(
        db, claim, "caregiver_approved",
        f"{user.full_name} approved access for {link.invited_name}.",
        actor=user, message_key="activity.caregiver_approved",
        metadata={
            "caregiver_email": link.invited_email,
            "permissions": link.permissions,
        },
    )
    db.commit()
    db.refresh(link)
    return caregiver_dict(link)


@router.patch("/caregivers/{caregiver_id}/permissions")
def update_permissions(
    caregiver_id: str,
    payload: PermissionUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    link = db.get(CaregiverPermission, caregiver_id)
    if not link:
        raise HTTPException(status_code=404, detail="Invitation not found")
    claim = claim_for_user(db, link.claim_id, user, "view_progress")
    require_owner(claim, user)
    if payload.permissions is not None:
        unknown = [p for p in payload.permissions if p not in PERMISSION_SCOPES]
        if unknown:
            raise HTTPException(status_code=400, detail=f"Unknown permissions: {', '.join(unknown)}")
        if not payload.permissions:
            raise HTTPException(
                status_code=400,
                detail="At least one permission must remain. To stop all access, revoke instead.",
            )
        link.permissions = payload.permissions
    if payload.status:
        if payload.status == "active" and not link.caregiver_id:
            raise HTTPException(
                status_code=400,
                detail="Approve the invitation with its verification code first.",
            )
        link.status = payload.status
        if payload.status == "active":
            link.consent_given_at = utcnow()
    log_event(
        db, claim, "permissions_updated",
        f"{user.full_name} changed the permissions for {link.invited_name}.",
        actor=user, message_key="activity.permissions_updated",
        metadata={"permissions": link.permissions, "status": link.status},
    )
    db.commit()
    db.refresh(link)
    return caregiver_dict(link)


@router.delete("/caregivers/{caregiver_id}")
def revoke_caregiver(
    caregiver_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    link = db.get(CaregiverPermission, caregiver_id)
    if not link:
        raise HTTPException(status_code=404, detail="Invitation not found")
    claim = claim_for_user(db, link.claim_id, user, "view_progress")
    require_owner(claim, user)
    link.status = "revoked"
    link.permissions = []
    log_event(
        db, claim, "access_revoked",
        f"{user.full_name} stopped access for {link.invited_name}.",
        actor=user, message_key="activity.access_revoked",
        metadata={"caregiver_email": link.invited_email},
    )
    db.commit()
    return {"revoked": True, "caregiver_id": link.id}


@router.get("/caregiver/overview")
def caregiver_overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if user.role != "caregiver":
        raise HTTPException(status_code=403, detail="This dashboard is for caregivers.")
    links = list(
        db.scalars(
            select(CaregiverPermission).where(
                (CaregiverPermission.caregiver_id == user.id)
                | (CaregiverPermission.invited_email == user.email)
            )
        )
    )
    shared = []
    pending = []
    for link in links:
        claim = link.claim
        if link.status == "active":
            readiness = orchestrator.calculate_claim_readiness(db, claim)
            shared.append(
                {
                    "claim": claim_dict(claim, readiness=readiness),
                    "permissions": link.permissions,
                    "link": caregiver_dict(link),
                    "senior_name": claim.senior.full_name,
                    "pending_action": (
                        readiness["issues"][0]["message"] if readiness["issues"] else None
                    ),
                }
            )
        elif link.status == "pending":
            pending.append(caregiver_dict(link))
    return {"claims": shared, "pending_invitations": pending, "caregiver_name": user.full_name}
