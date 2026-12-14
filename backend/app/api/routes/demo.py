from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Claim, User
from app.scripts.seed import reset_demo
from app.serializers import claim_dict, document_dict, user_dict

router = APIRouter(tags=["demo"])

DISCLAIMER = (
    "Sahaara prepares and organises claims for human review. It does not submit claims "
    "to insurers and cannot guarantee that a claim will be approved."
)

SAMPLE_QUESTIONS = [
    {
        "question": "Is the room rent covered under my policy?",
        "note": "Grounded answer with the clause, page and quote.",
    },
    {
        "question": "How much is the deductible for this hospital?",
        "note": "Shows the policy's own wording, not generic advice.",
    },
    {
        "question": "Are ambulance charges covered?",
        "note": "Cites the ambulance clause and any sub-limit.",
    },
    {
        "question": "Will my claim be approved?",
        "note": "Sahaara refuses to promise approval — by design.",
    },
]

WALKTHROUGH = [
    {
        "title": "Meet the senior home",
        "body": "A giant microphone, the greeting, progress and exactly one next action. No dashboard, no jargon.",
        "route": "/app/home",
        "role": "senior",
    },
    {
        "title": "See the one next action",
        "body": "The claim is blocked by conflicting admission dates. The card explains it in plain language and opens the fix.",
        "route": "/app/claim",
        "role": "senior",
    },
    {
        "title": "Review documents",
        "body": "Seven documents: policy, discharge summary, bills (one blurred), prescription and reports, each with extracted fields and source quotes.",
        "route": "/app/documents",
        "role": "senior",
    },
    {
        "title": "Ask the policy a question",
        "body": "Try the suggested questions. Answers carry a clause citation, and the assistant refuses to promise approval.",
        "route": "/app/assistant",
        "role": "senior",
    },
    {
        "title": "Check family permissions",
        "body": "Ananya Rao already has five scopes and can be revoked at any time. The senior always sees who has access.",
        "route": "/app/family",
        "role": "senior",
    },
    {
        "title": "Generate the draft pack",
        "body": "An inline PDF preview stamped DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER on every page.",
        "route": "/app/claim-pack",
        "role": "senior",
    },
    {
        "title": "Follow the activity trail",
        "body": "Every upload, field confirmation, question and permission change in chronological order.",
        "route": "/app/activity",
        "role": "senior",
    },
    {
        "title": "Switch to the caregiver",
        "body": "Ananya sees the same claim through her permissions only — no invite, approve or revoke controls.",
        "route": "/caregiver/overview",
        "role": "caregiver",
    },
]


@router.post("/demo/reset")
def reset_demo_data(db: Session = Depends(get_db)) -> dict:
    """Restore the seeded demonstration to its original state.

    Disabled in production unless ALLOW_DEMO_RESET=true so unauthenticated callers
    cannot wipe real user data.
    """
    from app.core.config import settings

    if settings.APP_ENV == "production" and not settings.ALLOW_DEMO_RESET:
        raise HTTPException(
            status_code=403,
            detail="Demo reset is disabled in production.",
        )
    result = reset_demo(db)
    return {"reset": True, **result}


@router.get("/demo/guide")
def demo_guide(db: Session = Depends(get_db)) -> dict:
    """Everything the seeded demonstration contains, for the guided demo page.

    Public on purpose: a presenter can read the whole prefilled case before
    signing in. No activity history or personal data beyond the fictional
    demonstration is exposed.
    """
    senior = db.scalar(
        select(User)
        .where(User.role == "senior", User.is_demo.is_(True))
        .order_by(User.created_at)
    )
    caregiver = db.scalar(
        select(User)
        .where(User.role == "caregiver", User.is_demo.is_(True))
        .order_by(User.created_at)
    )
    claim = (
        db.scalar(
            select(Claim).where(Claim.senior_id == senior.id).order_by(Claim.created_at)
        )
        if senior
        else None
    )

    personas = []
    for user in (senior, caregiver):
        if not user:
            continue
        personas.append(
            {
                **user_dict(user),
                "description": (
                    "Lakshmi Devi — 68, the claimant. Owns the claim and grants permissions."
                    if user.role == "senior"
                    else "Ananya Rao — 34, the daughter. Helps remotely with the scopes she was given."
                ),
            }
        )

    documents = []
    if claim:
        for document in claim.documents:
            documents.append(
                {
                    **document_dict(document, include_fields=False),
                    "is_unreadable": document.quality == "unreadable",
                    "field_count": len(document.fields),
                }
            )

    clauses = []
    if claim:
        for clause in sorted(claim.policy_clauses, key=lambda c: c.page):
            clauses.append(
                {
                    "section": clause.section,
                    "heading": clause.heading,
                    "page": clause.page,
                    "text": clause.text,
                    "simple": clause.simple_explanation,
                }
            )

    return {
        "personas": personas,
        "claim": claim_dict(claim, include_documents=False) if claim else None,
        "documents": documents,
        "policy_clauses": clauses,
        "sample_questions": SAMPLE_QUESTIONS,
        "walkthrough": WALKTHROUGH,
        "disclaimer": DISCLAIMER,
        "prefilled": {
            "claimant": "Lakshmi Devi, 68, Hyderabad",
            "hospital": "Sunrise Multispeciality Hospital",
            "stay": "4–6 December 2026 (acute gastroenteritis with dehydration)",
            "policy": "Sunrise Health Assurance, SUN-2024-887231, sum insured ₹5,00,000",
            "bill": "SMC/2026/1043, ₹84,500",
            "readiness": "60/100, step 2 of 5",
            "blocking_issues": [
                "conflicting_admission_dates",
                "missing_bank_details",
                "unreadable_document",
            ],
            "caregiver": "Ananya Rao, approved with all five permission scopes",
        },
    }
