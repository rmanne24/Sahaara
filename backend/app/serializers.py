"""Response serializers. Keeps API shapes stable and explicit."""
from __future__ import annotations

from app.models import (
    ActivityEvent,
    AssistantExchange,
    CaregiverPermission,
    Claim,
    ClaimPackVersion,
    Document,
    ExtractedField,
    User,
)
from app.services.extraction import DOC_TYPE_LABELS


def user_dict(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "language": user.language,
        "phone": user.phone,
        "accessibility": user.accessibility or {},
        "is_demo": user.is_demo,
    }


def document_dict(document: Document, include_fields: bool = True) -> dict:
    data = {
        "id": document.id,
        "claim_id": document.claim_id,
        "doc_type": document.doc_type,
        "doc_type_label": DOC_TYPE_LABELS.get(document.doc_type, "Other"),
        "original_filename": document.original_filename,
        "mime_type": document.mime_type,
        "size_bytes": document.size_bytes,
        "status": document.status,
        "quality": document.quality,
        "ocr_confidence": document.ocr_confidence,
        "page_count": document.page_count,
        "extraction_mode": document.extraction_mode,
        "processing_message": document.processing_message,
        "uploaded_by_role": document.uploaded_by_role,
        "uploaded_by_id": document.uploaded_by_id,
        "is_synthetic": document.is_synthetic,
        "has_text": bool(document.text_content),
        "created_at": document.created_at.isoformat(),
        "updated_at": document.updated_at.isoformat(),
        "file_url": f"/api/documents/{document.id}/file",
    }
    if include_fields:
        data["fields"] = [field_dict(f) for f in document.fields]
    return data


def field_dict(field: ExtractedField) -> dict:
    return {
        "id": field.id,
        "field_name": field.field_name,
        "value": field.value,
        "confidence": field.confidence,
        "source_page": field.source_page,
        "source_quote": field.source_quote,
        "status": field.status,
        "extractor": field.extractor,
        "document_id": field.document_id,
        "document_name": field.document.original_filename if field.document else None,
    }


def claim_dict(
    claim: Claim,
    readiness: dict | None = None,
    next_action: dict | None = None,
    access: dict | None = None,
    include_documents: bool = True,
) -> dict:
    data = {
        "id": claim.id,
        "reference": claim.reference,
        "senior_id": claim.senior_id,
        "senior_name": claim.senior.full_name if claim.senior else None,
        "title": claim.title,
        "status": claim.status,
        "stage": claim.stage,
        "language": claim.language,
        "source": claim.source,
        "claimant_name": claim.claimant_name,
        "policy_number": claim.policy_number,
        "insurer_name": claim.insurer_name,
        "hospital_name": claim.hospital_name,
        "admission_date": claim.admission_date.isoformat() if claim.admission_date else None,
        "discharge_date": claim.discharge_date.isoformat() if claim.discharge_date else None,
        "bill_number": claim.bill_number,
        "bill_amount": claim.bill_amount,
        "diagnosis": claim.diagnosis,
        "treatment_summary": claim.treatment_summary,
        "intent_transcript": claim.intent_transcript,
        "created_at": claim.created_at.isoformat(),
        "updated_at": claim.updated_at.isoformat(),
        "confirmed_at": claim.confirmed_at.isoformat() if claim.confirmed_at else None,
        "document_count": len(claim.documents),
        "caregiver_count": len([c for c in claim.caregiver_links if c.status == "active"]),
        "pack_count": len(claim.packs),
    }
    if include_documents:
        data["documents"] = [document_dict(d, include_fields=False) for d in claim.documents]
    if readiness is not None:
        data["readiness"] = readiness
    if next_action is not None:
        data["next_action"] = next_action
    if access is not None:
        data["access"] = access
    return data


def caregiver_dict(link: CaregiverPermission) -> dict:
    return {
        "id": link.id,
        "claim_id": link.claim_id,
        "caregiver_id": link.caregiver_id,
        "invited_name": link.invited_name,
        "invited_email": link.invited_email,
        "relationship_label": link.relationship_label,
        "status": link.status,
        "permissions": link.permissions or [],
        "consent_given_at": link.consent_given_at.isoformat() if link.consent_given_at else None,
        "created_at": link.created_at.isoformat(),
        "updated_at": link.updated_at.isoformat(),
    }


def activity_dict(event: ActivityEvent) -> dict:
    return {
        "id": event.id,
        "claim_id": event.claim_id,
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "actor_name": event.actor_name,
        "event_type": event.event_type,
        "message": event.message,
        "message_key": event.message_key,
        "metadata": event.metadata_json or {},
        "created_at": event.created_at.isoformat(),
    }


def pack_dict(pack: ClaimPackVersion) -> dict:
    return {
        "id": pack.id,
        "claim_id": pack.claim_id,
        "version": pack.version,
        "status": pack.status,
        "readiness_score": pack.readiness_score,
        "readiness_breakdown": pack.readiness_breakdown,
        "summary": pack.summary,
        "disclaimer": pack.disclaimer,
        "created_at": pack.created_at.isoformat(),
        "download_url": f"/api/claim-packs/{pack.id}/download",
        "preview_url": f"/api/claim-packs/{pack.id}/download?inline=true",
    }


def exchange_dict(exchange: AssistantExchange) -> dict:
    citations = exchange.citations if isinstance(exchange.citations, list) else []
    grounded = bool(exchange.grounded)
    provider = exchange.provider or "demo"
    refused_guarantee = provider == "guardrail"
    confidence = 0.0 if (not grounded or not citations) else None
    return {
        "id": exchange.id,
        "question": exchange.question,
        "answer": exchange.answer,
        "language": exchange.language or "en",
        "citations": citations,
        "grounded": grounded,
        "refused_guarantee": refused_guarantee,
        "confidence": confidence,
        "provider": provider,
        "created_at": exchange.created_at.isoformat(),
    }
