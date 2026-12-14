from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models import Claim, Document, ExtractedField, PolicyClause, User
from app.orchestrator import orchestrator
from app.serializers import document_dict
from app.services.activity import log_event
from app.services.extraction import DOC_TYPES
from app.services.permissions import claim_for_user
from app.services.storage import (
    UploadValidationError,
    delete_stored_file,
    is_remote_path,
    read_stored_bytes,
    save_upload,
    validate_upload,
)

router = APIRouter(tags=["documents"])


@router.post("/claims/{claim_id}/documents", status_code=201)
async def upload_document(
    claim_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form(default="other"),
    replace_document_id: str | None = Form(default=None),
    process_now: bool = Form(default=True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "upload_documents")
    if doc_type not in DOC_TYPES:
        raise HTTPException(status_code=400, detail=f"'{doc_type}' is not a supported document type.")

    content = await file.read()
    try:
        extension = validate_upload(file.filename or "", file.content_type, content)
    except UploadValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    old: Document | None = None
    if replace_document_id:
        if not process_now:
            raise HTTPException(
                status_code=400,
                detail="Replacement documents must be processed immediately.",
            )
        candidate = db.get(Document, replace_document_id)
        if candidate and candidate.claim_id != claim.id:
            raise HTTPException(status_code=403, detail="Cannot replace a document from another claim.")
        old = candidate

    path = save_upload(
        claim.id,
        content,
        extension,
        content_type=file.content_type or "application/octet-stream",
    )
    document = Document(
        claim_id=claim.id,
        uploaded_by_id=user.id,
        uploaded_by_role="senior" if user.role == "senior" else "caregiver",
        doc_type=doc_type if doc_type != "other" else "other",
        original_filename=(file.filename or f"document{extension}")[:255],
        stored_path=str(path),
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        status="uploaded",
    )
    db.add(document)
    db.flush()

    log_event(
        db, claim, "document_uploaded",
        f"{user.full_name} uploaded {document.original_filename}.",
        actor=user, message_key="activity.document_uploaded",
        metadata={
            "document_id": document.id,
            "doc_type": document.doc_type,
            "uploader_role": document.uploaded_by_role,
            "size_bytes": document.size_bytes,
        },
    )

    db.commit()
    replaced = False
    if process_now:
        try:
            orchestrator.process_document(db, claim, document, user)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            db.execute(delete(ExtractedField).where(ExtractedField.document_id == document.id))
            failed_doc = db.get(Document, document.id)
            if failed_doc:
                failed_doc.status = "failed"
                failed_doc.processing_message = "Document processing failed; existing document was preserved."
                db.commit()
            raise HTTPException(
                status_code=500,
                detail="Document processing failed; existing document was preserved.",
            ) from exc

    db.refresh(document)
    if old and old.id != document.id and document.status == "processed" and document.quality != "unreadable":
        db.execute(
            delete(PolicyClause).where(
                PolicyClause.claim_id == claim.id,
                PolicyClause.document_id == old.id,
            )
        )
        delete_stored_file(old.stored_path)
        db.delete(old)
        log_event(
            db, claim, "document_replaced",
            f"An earlier copy of {old.original_filename} was replaced.",
            actor=user, message_key="activity.document_replaced",
            metadata={"replaced_document_id": replace_document_id},
        )
        replaced = True

    orchestrator.recalculate(db, claim)
    db.commit()
    db.refresh(document)

    readiness = orchestrator.calculate_claim_readiness(db, claim)
    from app.services.next_action import derive_next_action

    return {
        "document": document_dict(document),
        "replaced": replaced,
        "claim": {
            "id": claim.id,
            "status": claim.status,
            "stage": claim.stage,
        },
        "readiness": readiness,
        "next_action": derive_next_action(db, claim, readiness),
    }


@router.get("/claims/{claim_id}/documents")
def list_documents(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    if user.role == "caregiver":
        claim_for_user(db, claim_id, user, "view_documents")
    return {
        "documents": [document_dict(d) for d in claim.documents],
        "counts": {
            "total": len(claim.documents),
            "processed": len([d for d in claim.documents if d.status == "processed"]),
            "failed": len([d for d in claim.documents if d.status == "failed"]),
        },
    }


def _document_for_user(db: Session, document_id: str, user: User) -> tuple[Document, Claim]:
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    claim = claim_for_user(db, document.claim_id, user, "view_documents")
    return document, claim


@router.get("/documents/{document_id}")
def get_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document, claim = _document_for_user(db, document_id, user)
    data = document_dict(document)
    data["claim_reference"] = claim.reference
    data["text_preview"] = (document.text_content or "")[:1500]
    return data


@router.get("/documents/{document_id}/file")
def get_document_file(
    document_id: str,
    inline: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    document, _ = _document_for_user(db, document_id, user)
    disposition = "inline" if inline else "attachment"
    if is_remote_path(document.stored_path):
        content = read_stored_bytes(document.stored_path)
        if content is None:
            raise HTTPException(status_code=404, detail="The stored file is no longer available.")
        return Response(
            content=content,
            media_type=document.mime_type,
            headers={
                "Content-Disposition": f'{disposition}; filename="{document.original_filename}"'
            },
        )
    path = Path(document.stored_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="The stored file is no longer available.")
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.original_filename,
        content_disposition_type=disposition,
    )


SAMPLE_DOCUMENTS = {
    "bank_details": "bank_details.pdf",
    "hospital_bill": "hospital_bill_1042.pdf",
    "discharge_summary": "discharge_summary.pdf",
    "policy": "insurance_policy.pdf",
    "prescription": "prescription.pdf",
    "investigation_report": "investigation_report.pdf",
}


@router.post("/claims/{claim_id}/documents/sample", status_code=201)
@router.post("/claims/{claim_id}/documents/demo-sample", status_code=201, include_in_schema=False)
def upload_sample_document(
    claim_id: str,
    doc_type: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Attach one of the generated demonstration documents.

    This exists so the seeded story can be continued without hunting for a file on
    disk. The response states that a demo document was used.
    """
    claim = claim_for_user(db, claim_id, user, "upload_documents")
    if doc_type not in SAMPLE_DOCUMENTS:
        raise HTTPException(status_code=400, detail="That demo document is not available.")

    from app.scripts.generate_synthetic_docs import (
        generate_bank_details,
        generate_bill_1,
        generate_discharge_summary,
        generate_investigation_report,
        generate_policy,
        generate_prescription,
    )

    generators = {
        "bank_details": generate_bank_details,
        "hospital_bill": generate_bill_1,
        "discharge_summary": generate_discharge_summary,
        "policy": generate_policy,
        "prescription": generate_prescription,
        "investigation_report": generate_investigation_report,
    }
    target = settings.STORAGE_DIR / "samples" / SAMPLE_DOCUMENTS[doc_type]
    generated = generators[doc_type](target)
    content = generated.read_bytes()
    # Keep a per-claim copy: deleting this document must never remove a file that
    # another claim (or the sample library) still references.
    path = save_upload(claim.id, content, ".pdf")

    document = Document(
        claim_id=claim.id,
        uploaded_by_id=user.id,
        uploaded_by_role="senior" if user.role == "senior" else "caregiver",
        doc_type=doc_type,
        original_filename=SAMPLE_DOCUMENTS[doc_type],
        stored_path=str(path),
        mime_type="application/pdf",
        size_bytes=len(content),
        status="uploaded",
        is_synthetic=True,
    )
    db.add(document)
    db.flush()
    log_event(
        db, claim, "document_uploaded",
        f"{user.full_name} added the demo {doc_type.replace('_', ' ')}.",
        actor=user, message_key="activity.document_uploaded",
        metadata={"document_id": document.id, "doc_type": doc_type, "demo_sample": True},
    )
    db.commit()
    orchestrator.process_document(db, claim, document, user)
    orchestrator.recalculate(db, claim)
    db.commit()
    db.refresh(document)

    readiness = orchestrator.calculate_claim_readiness(db, claim)
    from app.services.next_action import derive_next_action

    return {
        "document": document_dict(document),
        "demo_document": True,
        "notice": "A generated demonstration document was attached so the story can continue.",
        "readiness": readiness,
        "next_action": derive_next_action(db, claim, readiness),
    }


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    claim = claim_for_user(db, document.claim_id, user, "view_documents")
    if claim.senior_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the senior can delete a document. Ask them to remove it.",
        )
    filename = document.original_filename
    delete_stored_file(document.stored_path)
    db.delete(document)
    log_event(
        db, claim, "document_deleted",
        f"{user.full_name} deleted {filename}.",
        actor=user, message_key="activity.document_deleted",
        metadata={"document_id": document_id},
    )
    db.commit()
    orchestrator.recalculate(db, claim)
    return {"deleted": True, "document_id": document_id}
