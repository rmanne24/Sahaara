from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.services.llm import llm_available
from app.services.ocr import tesseract_available
from app.services.sie import sie_client

router = APIRouter(tags=["system"])


@router.get("/system/status")
def system_status(db: Session = Depends(get_db)) -> dict:
    """Transparency endpoint: what is live and what is a labelled demo."""
    llm_mode = "live" if llm_available() else "demo"
    stt_mode = "live" if sie_client.is_configured or settings.OPENAI_API_KEY else "demo"
    ocr_mode = "live" if tesseract_available() else "pdf_text_layer_only"
    return {
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": {
            "engine": "sqlite" if settings.is_sqlite else "postgresql",
            "connected": True,
        },
        "sie": sie_client.status(),
        "llm": {
            "mode": llm_mode,
            "provider": settings.OPENAI_MODEL if llm_available() else "deterministic_template",
            "missing": [] if llm_available() else ["OPENAI_API_KEY"],
        },
        "speech_to_text": {
            "mode": stt_mode,
            "providers": {
                "sie": sie_client.is_configured,
                "openai_whisper": bool(settings.OPENAI_API_KEY),
                "demo": True,
            },
        },
        "ocr": {
            "mode": ocr_mode,
            "pdf_text_layer": True,
            "tesseract": tesseract_available(),
        },
        "disclaimer": (
            "Sahaara prepares and organises reimbursement claims for human review. "
            "It does not submit claims and does not guarantee insurer approval."
        ),
    }


@router.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict:
    claims = db.execute(text("SELECT COUNT(*) FROM claims")).scalar() or 0
    documents = db.execute(text("SELECT COUNT(*) FROM documents")).scalar() or 0
    return {"claims": claims, "documents": documents}
