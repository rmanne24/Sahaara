"""Speech-to-text service.

Providers, in order of preference:
  * SIE `/v1/audio/transcriptions` when SIE_API_KEY is present
  * OpenAI Whisper when OPENAI_API_KEY is present
  * deterministic demo transcript, always labelled `is_demo`

A demo transcript is never presented as a real transcription: the API returns
`mode: "demo"`, a notice, and the frontend labels it before a claim is created.
"""
from __future__ import annotations

import logging

import httpx

from app.core.config import settings
from app.services.nlu import DEMO_TRANSCRIPTS, parse_intake
from app.services.sie import sie_client

logger = logging.getLogger("sahaara.stt")

SUPPORTED_LANGUAGES = ("en", "te", "hi")


def _openai_available() -> bool:
    return bool(settings.OPENAI_API_KEY)


def _demo_result(language: str, reason: str) -> dict:
    transcript = DEMO_TRANSCRIPTS.get(language, DEMO_TRANSCRIPTS["en"])
    return {
        "transcript": transcript,
        "language": language,
        "provider": "demo",
        "mode": "demo",
        "is_demo": True,
        "confidence": 0.99,
        "duration_seconds": None,
        "notice": reason,
        "intake": parse_intake(transcript),
    }


def transcribe_audio(
    content: bytes, filename: str, language: str | None, provider: str | None = None
) -> dict:
    language = language if language in SUPPORTED_LANGUAGES else "en"
    chosen = (provider or settings.STT_PROVIDER).lower()

    if not content:
        return {
            "transcript": "",
            "language": language,
            "provider": "none",
            "mode": "error",
            "is_demo": False,
            "confidence": 0.0,
            "notice": "No audio was received, so nothing was transcribed.",
            "intake": None,
        }

    use_sie = chosen in {"auto", "sie"} and sie_client.is_configured
    use_openai = chosen in {"auto", "openai"} and _openai_available()

    if chosen == "openai" and not use_openai:
        return _demo_result(language, "OpenAI is not configured (OPENAI_API_KEY missing).")
    if chosen == "sie" and not use_sie:
        return _demo_result(language, "SIE is not configured (SIE_API_KEY missing).")

    if use_sie:
        payload = sie_client.transcribe(filename, content, language)
        if payload and payload.get("text"):
            transcript = str(payload["text"]).strip()
            return {
                "transcript": transcript,
                "language": payload.get("language", language),
                "provider": "sie",
                "mode": "live",
                "is_demo": False,
                "confidence": float(payload.get("confidence", 0.9) or 0.9),
                "duration_seconds": payload.get("duration"),
                "notice": None,
                "intake": parse_intake(transcript),
            }

    if use_openai:
        try:
            response = httpx.post(
                f"{settings.OPENAI_BASE_URL.rstrip('/')}/audio/transcriptions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                files={"file": (filename, content)},
                data={"model": settings.STT_MODEL, "language": language},
                timeout=settings.LLM_TIMEOUT_SECONDS * 3,
            )
            response.raise_for_status()
            transcript = str(response.json().get("text", "")).strip()
            if transcript:
                return {
                    "transcript": transcript,
                    "language": language,
                    "provider": "openai",
                    "mode": "live",
                    "is_demo": False,
                    "confidence": 0.92,
                    "duration_seconds": None,
                    "notice": None,
                    "intake": parse_intake(transcript),
                }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Whisper transcription failed: %s", exc)

    return _demo_result(
        language,
        "No speech-to-text provider is configured, so this is a demo transcript. "
        "You can edit it before creating the claim.",
    )
