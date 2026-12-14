from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models import ClaimPackVersion, User
from app.orchestrator import orchestrator
from app.schemas import ClaimPackRequest
from app.serializers import claim_dict, pack_dict
from app.services.permissions import claim_for_user
from app.services.storage import is_remote_path, read_stored_bytes

router = APIRouter(tags=["claim-pack"])


@router.get("/claims/{claim_id}/claim-packs")
def list_packs(
    claim_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    return {"packs": [pack_dict(pack) for pack in sorted(claim.packs, key=lambda p: -p.version)]}


@router.post("/claims/{claim_id}/claim-pack", status_code=201)
def create_pack(
    claim_id: str,
    payload: ClaimPackRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    claim = claim_for_user(db, claim_id, user, "view_progress")
    if claim.senior_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the senior can generate the final claim pack.",
        )
    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Please review the claim and confirm before the report is generated.",
        )
    if not claim.documents:
        raise HTTPException(
            status_code=400,
            detail="Add your documents first — a claim pack without documents cannot be reviewed.",
        )
    pack = orchestrator.create_claim_pack(db, claim, user, confirmed=True)
    readiness = orchestrator.calculate_claim_readiness(db, claim)
    return {
        "pack": pack_dict(pack),
        "claim": claim_dict(claim),
        "readiness": readiness,
    }


@router.get("/claim-packs/{pack_id}")
def get_pack(
    pack_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    pack = db.get(ClaimPackVersion, pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Claim pack not found")
    claim_for_user(db, pack.claim_id, user, "view_documents")
    data = pack_dict(pack)
    data["claim"] = claim_dict(pack.claim, include_documents=False)
    return data


@router.get("/claim-packs/{pack_id}/download")
def download_pack(
    pack_id: str,
    inline: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pack = db.get(ClaimPackVersion, pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Claim pack not found")
    claim = claim_for_user(db, pack.claim_id, user, "view_documents")
    filename = f"Sahaara-claim-pack-{claim.reference}-v{pack.version}.pdf"
    disposition = "inline" if inline else "attachment"
    if is_remote_path(pack.file_path):
        content = read_stored_bytes(pack.file_path)
        if content is None:
            raise HTTPException(status_code=404, detail="The generated PDF is no longer available.")
        return Response(
            content=content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'{disposition}; filename="{filename}"',
                "X-Sahaara-Status": "DRAFT-NOT-SUBMITTED",
            },
        )
    path = Path(pack.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="The generated PDF is no longer available.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        content_disposition_type=disposition,
        headers={"X-Sahaara-Status": "DRAFT-NOT-SUBMITTED"},
    )
