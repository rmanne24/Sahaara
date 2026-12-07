from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import Document, User
from app.orchestrator import orchestrator
from app.serializers import document_dict
from app.services.permissions import claim_for_user

router = APIRouter(tags=["processing"])


@router.post("/documents/{document_id}/process")
def process_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    claim = claim_for_user(db, document.claim_id, user, "upload_documents")
    orchestrator.process_document(db, claim, document, user)
    orchestrator.recalculate(db, claim)
    db.commit()
    db.refresh(document)
    readiness = orchestrator.calculate_claim_readiness(db, claim)
    return {"document": document_dict(document), "readiness": readiness}
