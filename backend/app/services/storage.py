"""Safe document storage with type and size validation."""
from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings

MAGIC_SIGNATURES = {
    b"%PDF": ".pdf",
    b"\x89PNG\r\n\x1a\n": ".png",
    b"\xff\xd8\xff": ".jpg",
}


class UploadValidationError(ValueError):
    pass


def validate_upload(filename: str, content_type: str | None, content: bytes) -> str:
    """Return the safe extension or raise UploadValidationError."""
    if not content:
        raise UploadValidationError("The file is empty. Please choose a document to upload.")
    if len(content) > settings.MAX_UPLOAD_BYTES:
        limit_mb = settings.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise UploadValidationError(f"The file is larger than {limit_mb} MB.")

    ext = Path(filename or "").suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            "Only PDF, PNG and JPG files are accepted. Please convert your document and try again."
        )
    if content_type and content_type not in settings.ALLOWED_MIME_TYPES:
        raise UploadValidationError(
            f"The file type '{content_type}' is not supported. Please upload a PDF or a photo."
        )

    detected = next(
        (suffix for signature, suffix in MAGIC_SIGNATURES.items() if content.startswith(signature)),
        None,
    )
    if detected is None:
        raise UploadValidationError(
            "This file does not look like a real PDF or photo. Please upload the original document."
        )
    if detected == ".jpg" and ext == ".jpeg":
        return ".jpeg"
    return detected


def save_upload(claim_id: str, content: bytes, extension: str) -> Path:
    folder = settings.STORAGE_DIR / claim_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{extension}"
    path.write_bytes(content)
    return path


def delete_stored_file(path: str | None) -> None:
    if not path:
        return
    try:
        actual = Path(path).resolve()
        storage_root = settings.STORAGE_DIR.resolve()
        if storage_root in actual.parents and actual.exists():
            actual.unlink()
    except OSError:
        pass
