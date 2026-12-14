"""Safe document and claim-pack storage with optional Vercel Blob persistence."""
from __future__ import annotations

import logging
from pathlib import Path
import uuid

import httpx

from app.core.config import settings

logger = logging.getLogger("sahaara.storage")

VERCEL_BLOB_API = "https://blob.vercel-storage.com"

MAGIC_SIGNATURES = {
    b"%PDF": ".pdf",
    b"\x89PNG\r\n\x1a\n": ".png",
    b"\xff\xd8\xff": ".jpg",
}


class UploadValidationError(ValueError):
    pass


def blob_enabled() -> bool:
    return bool(settings.BLOB_READ_WRITE_TOKEN and settings.BLOB_READ_WRITE_TOKEN.strip())


def is_remote_path(path: str | None) -> bool:
    return bool(path and (path.startswith("https://") or path.startswith("http://")))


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
            f"The file type '{content_type}' is supported only for PDFs or photos, not '{content_type}'."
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


def _put_vercel_blob(pathname: str, content: bytes, content_type: str) -> str:
    token = settings.BLOB_READ_WRITE_TOKEN.strip()  # type: ignore[union-attr]
    response = httpx.put(
        f"{VERCEL_BLOB_API}/{pathname.lstrip('/')}",
        content=content,
        headers={
            "Authorization": f"Bearer {token}",
            "x-api-version": "7",
            "x-content-type": content_type,
            "x-add-random-suffix": "0",
        },
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()
    return str(data["url"])


def save_bytes(
    folder_name: str,
    content: bytes,
    extension: str,
    content_type: str = "application/octet-stream",
    filename: str | None = None,
) -> str:
    """Persist bytes to Vercel Blob (when configured) or local STORAGE_DIR."""
    name = filename or f"{uuid.uuid4().hex}{extension}"
    if blob_enabled():
        try:
            return _put_vercel_blob(f"sahaara/{folder_name}/{name}", content, content_type)
        except httpx.HTTPError as exc:
            logger.warning("Vercel Blob upload failed, falling back to local disk: %s", exc)
    folder = settings.STORAGE_DIR / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(content)
    return str(path)


def save_upload(claim_id: str, content: bytes, extension: str, content_type: str = "application/octet-stream") -> str:
    return save_bytes(claim_id, content, extension, content_type=content_type)


def read_stored_bytes(path_or_url: str | None) -> bytes | None:
    if not path_or_url:
        return None
    if is_remote_path(path_or_url):
        try:
            response = httpx.get(path_or_url, timeout=20.0)
            if response.status_code == 200:
                return response.content
        except httpx.HTTPError as exc:
            logger.warning("Failed to fetch remote stored object: %s", exc)
        return None
    path = Path(path_or_url)
    if not path.exists():
        return None
    return path.read_bytes()


def delete_stored_file(path: str | None) -> None:
    if not path:
        return
    if is_remote_path(path) and blob_enabled():
        try:
            token = settings.BLOB_READ_WRITE_TOKEN.strip()  # type: ignore[union-attr]
            httpx.post(
                f"{VERCEL_BLOB_API}/delete",
                json={"urls": [path]},
                headers={"Authorization": f"Bearer {token}", "x-api-version": "7"},
                timeout=10.0,
            )
        except httpx.HTTPError:
            pass
        return
    try:
        actual = Path(path).resolve()
        storage_root = settings.STORAGE_DIR.resolve()
        if storage_root in actual.parents and actual.exists():
            actual.unlink()
    except OSError:
        pass
