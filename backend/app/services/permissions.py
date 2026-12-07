"""Backend permission enforcement for senior and caregiver access.

Every claim-scoped route funnels through `claim_for_user`, which decides access
from the database (never from client-supplied ids or roles) and raises 403 when a
caregiver does not hold the required scope.
"""
from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CaregiverPermission, Claim, User

PERMISSION_SCOPES: dict[str, dict] = {
    "view_progress": {
        "label": {"en": "View claim progress", "te": "క్లెయిమ్ పురోగతిని చూడటం", "hi": "दावे की प्रगति देखना"},
        "description": {
            "en": "See how far the claim has progressed and what is pending.",
            "te": "క్లెయిమ్ ఎంత వరకు వచ్చిందో, ఏమి పెండింగ్‌లో ఉందో చూడటం.",
            "hi": "दावा कितना आगे बढ़ा और क्या बाकी है, यह देखना।",
        },
    },
    "view_documents": {
        "label": {"en": "View documents", "te": "పత్రాలను చూడటం", "hi": "दस्तावेज़ देखना"},
        "description": {
            "en": "Open the medical and insurance documents attached to this claim.",
            "te": "ఈ క్లెయిమ్‌తో ఉన్న వైద్య, బీమా పత్రాలను తెరవడం.",
            "hi": "इस दावे से जुड़े मेडिकल और बीमा दस्तावेज़ खोलना।",
        },
    },
    "upload_documents": {
        "label": {"en": "Upload missing documents", "te": "మిస్ అయిన పత్రాలను అప్‌లోడ్ చేయడం", "hi": "छूटे दस्तावेज़ अपलोड करना"},
        "description": {
            "en": "Add a document that is still missing so the claim can move forward.",
            "te": "మిస్ అయిన పత్రాన్ని జోడించి క్లెయిమ్‌ను ముందుకు సాగించడం.",
            "hi": "बचा हुआ दस्तावेज़ जोड़कर दावा आगे बढ़ाना।",
        },
    },
    "view_policy_explanations": {
        "label": {"en": "View policy explanations", "te": "పాలసీ వివరణలను చూడటం", "hi": "पॉलिसी की व्याख्या देखना"},
        "description": {
            "en": "Read the policy questions and answers shown to the senior.",
            "te": "సీనియర్‌కు చూపిన పాలసీ ప్రశ్నలు మరియు సమాధానాలను చదవడం.",
            "hi": "वरिष्ठ को दिखाए गए पॉलिसी प्रश्न और उत्तर पढ़ना।",
        },
    },
    "update_claim_information": {
        "label": {"en": "Help update claim information", "te": "క్లెయిమ్ వివరాలను అప్‌డేట్ చేయడంలో సహాయం", "hi": "दावे की जानकारी अपडेट करने में मदद"},
        "description": {
            "en": "Correct hospital dates or bill details after checking with the senior.",
            "te": "సీనియర్‌ను అడిగి ఆసుపత్రి తేదీలు లేదా బిల్లు వివరాలు సరిచేయడం.",
            "hi": "वरिष्ठ से पूछकर अस्पताल की तारीखें या बिल की जानकारी ठीक करना।",
        },
    },
}

ALL_SCOPES = tuple(PERMISSION_SCOPES.keys())


def _forbidden(detail: str = "You do not have permission for this action.") -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def active_caregiver_links(db: Session, claim_id: str) -> list[CaregiverPermission]:
    return list(
        db.scalars(
            select(CaregiverPermission).where(
                CaregiverPermission.claim_id == claim_id,
                CaregiverPermission.status == "active",
            )
        )
    )


def claim_for_user(
    db: Session, claim_id: str, user: User, scope: str = "view_progress"
) -> Claim:
    if scope not in PERMISSION_SCOPES:
        raise HTTPException(status_code=400, detail=f"Unknown permission scope: {scope}")
    claim = db.get(Claim, claim_id)
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found")
    if claim.senior_id == user.id:
        return claim
    if user.role != "caregiver":
        raise _forbidden()
    link = db.scalar(
        select(CaregiverPermission).where(
            CaregiverPermission.claim_id == claim_id,
            CaregiverPermission.caregiver_id == user.id,
            CaregiverPermission.status == "active",
        )
    )
    if not link:
        raise _forbidden("This claim has not been shared with you, or access was revoked.")
    if scope not in (link.permissions or []):
        raise _forbidden(
            f"The senior has not given you the '{PERMISSION_SCOPES[scope]['label']['en']}' permission."
        )
    return claim


def claims_for_user(db: Session, user: User) -> list[Claim]:
    if user.role == "caregiver":
        stmt = (
            select(Claim)
            .join(CaregiverPermission, CaregiverPermission.claim_id == Claim.id)
            .where(
                CaregiverPermission.caregiver_id == user.id,
                CaregiverPermission.status == "active",
            )
            .order_by(Claim.created_at.desc())
        )
    else:
        stmt = select(Claim).where(Claim.senior_id == user.id).order_by(Claim.created_at.desc())
    return list(db.scalars(stmt))


def caregiver_access_level(db: Session, claim: Claim, user: User) -> dict:
    """Describe the caller's access to a claim, used by the UI to hide actions."""
    if claim.senior_id == user.id:
        return {"role": "senior", "permissions": list(ALL_SCOPES), "is_owner": True}
    link = db.scalar(
        select(CaregiverPermission).where(
            CaregiverPermission.claim_id == claim.id,
            CaregiverPermission.caregiver_id == user.id,
            CaregiverPermission.status == "active",
        )
    )
    return {
        "role": "caregiver" if link else "none",
        "permissions": list(link.permissions) if link and link.permissions else [],
        "is_owner": False,
    }


def require_owner(claim: Claim, user: User) -> None:
    if claim.senior_id != user.id:
        raise _forbidden("Only the senior can change this setting.")
