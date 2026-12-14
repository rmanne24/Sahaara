"""Text/OCR extraction from uploaded documents.

PDF text layers are read for real with pypdf. Raster OCR uses Tesseract when the
optional dependency is installed; otherwise the service reports `demo` mode and
a low confidence so the rest of the product never presents invented values as
extracted facts.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat
from pypdf import PdfReader

from app.core.config import settings
from app.services.storage import read_stored_bytes

logger = logging.getLogger("sahaara.ocr")


@dataclass
class OCRResult:
    text: str = ""
    confidence: float = 0.0
    mode: str = "demo"
    quality: str = "good"
    page_count: int = 1
    message: str | None = None
    pages: list[str] = field(default_factory=list)


def _image_sharpness(image: Image.Image) -> float:
    grayscale = image.convert("L")
    edges = grayscale.filter(ImageFilter.FIND_EDGES)
    return float(ImageStat.Stat(edges).var[0])


def _looks_unreadable(image: Image.Image) -> tuple[bool, str]:
    width, height = image.size
    sharpness = _image_sharpness(image)
    brightness = ImageStat.Stat(image.convert("L")).mean[0]
    if width < 240 or height < 240:
        return True, "The picture is too small to read clearly."
    if sharpness < 220:
        return True, "The picture is blurry, so the text could not be read."
    if brightness < 45:
        return True, "The picture is too dark to read."
    if brightness > 240:
        return True, "The picture is too bright and washed out."
    return False, ""


def tesseract_available() -> bool:
    try:  # pragma: no cover - optional dependency
        import pytesseract  # noqa: F401

        pytesseract.get_tesseract_version()
        return True
    except Exception:  # noqa: BLE001
        return False


def extract_text(path: str, mime_type: str, filename: str = "") -> OCRResult:
    raw_bytes = read_stored_bytes(path)
    if raw_bytes is None:
        return OCRResult(
            mode="demo", quality="unreadable", message="The file could not be found."
        )

    if mime_type == "application/pdf" or filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
        except Exception as exc:  # noqa: BLE001
            logger.warning("PDF parse failed: %s", exc)
            return OCRResult(
                mode="demo",
                quality="unreadable",
                message="This PDF could not be opened. Please upload it again.",
            )
        text = "\n".join(p for p in pages if p)
        if len(text.strip()) >= 40:
            return OCRResult(
                text=text,
                confidence=0.93,
                mode="pdf_text_layer",
                quality="good",
                page_count=max(len(pages), 1),
                pages=pages,
            )
        return OCRResult(
            text=text,
            confidence=0.2,
            mode="demo",
            quality="unreadable",
            page_count=max(len(pages), 1),
            message=(
                "This PDF has no readable text layer (it looks like a scan). "
                "Raster OCR is not configured, so please upload a clearer file."
            ),
            pages=pages,
        )

    # Images ---------------------------------------------------------------
    try:
        image = Image.open(io.BytesIO(raw_bytes))
        image.load()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Image open failed: %s", exc)
        return OCRResult(mode="demo", quality="unreadable", message="This image is damaged.")

    unreadable, reason = _looks_unreadable(image)
    if unreadable:
        return OCRResult(mode="demo", quality="unreadable", confidence=0.08, message=reason)

    provider = settings.OCR_PROVIDER
    if provider in {"auto", "tesseract"} and tesseract_available():  # pragma: no cover
        try:
            import pytesseract

            text = pytesseract.image_to_string(image)
            if len(text.strip()) > 20:
                return OCRResult(
                    text=text, confidence=0.78, mode="tesseract", quality="good"
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Tesseract OCR failed: %s", exc)

    return OCRResult(
        text="",
        confidence=0.25,
        mode="demo",
        quality="low",
        message=(
            "The picture is clear but text recognition for images is not configured. "
            "Sahaara will ask you to confirm the details instead of guessing."
        ),
    )
