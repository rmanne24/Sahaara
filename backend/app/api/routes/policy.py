from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import User
from app.orchestrator import orchestrator
from app.schemas import PolicyQuestionRequest
from app.serializers import exchange_dict
from app.services.permissions import claim_for_user
from app.services.sie import sie_client

router = APIRouter(tags=["policy"])


@router.post("/claims/{claim_id}/policy/ask")
def ask_policy(
    claim_id: str,
    payload: PolicyQuestionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_policy_explanations")
    answer = orchestrator.answer_policy_question(
        db, claim, user, payload.question, payload.language
    )
    answer["sie"] = {
        "configured": sie_client.is_configured,
        "mode": "live" if sie_client.is_configured else "demo",
    }
    return answer


@router.get("/claims/{claim_id}/policy/exchanges")
def policy_history(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_policy_explanations")
    exchanges = sorted(claim_id_exchanges(db, claim.id), key=lambda e: e.created_at)
    return {"exchanges": [exchange_dict(e) for e in exchanges]}


def claim_id_exchanges(db: Session, claim_id: str):
    from sqlalchemy import select

    from app.models import AssistantExchange

    return list(db.scalars(select(AssistantExchange).where(AssistantExchange.claim_id == claim_id)))


@router.get("/claims/{claim_id}/policy/clauses")
def policy_clauses(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_policy_explanations")
    return {
        "clauses": [
            {
                "id": c.id,
                "document_id": c.document_id,
                "section": c.section,
                "heading": c.heading,
                "page": c.page,
                "clause_type": c.clause_type,
                "source": c.source,
                "text": c.text,
                "simple": c.simple_explanation,
            }
            for c in claim.policy_clauses
        ]
    }
