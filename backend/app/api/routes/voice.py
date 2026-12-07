from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.orchestrator import orchestrator
from app.services.nlu import DEMO_TRANSCRIPTS
from app.services.sie import sie_client

router = APIRouter(tags=["voice"])

MAX_AUDIO_BYTES = 20 * 1024 * 1024


@router.post("/voice/transcribe")
async def transcribe(
    audio: UploadFile | None = File(default=None),
    language: str = Form(default="en"),
    provider: str | None = Form(default=None),
) -> dict:
    content = b""
    filename = "voice-note.webm"
    if audio is not None:
        filename = audio.filename or filename
        content = await audio.read()
        if len(content) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="That recording is too long. Please try a shorter one.")
        if not content:
            raise HTTPException(status_code=400, detail="The recording was empty. Please try again.")

    result = orchestrator.transcribe_voice(content, filename, language, provider)
    result["demo_transcripts"] = DEMO_TRANSCRIPTS
    result["provider_status"] = {
        "sie_configured": sie_client.is_configured,
        "mode": result["mode"],
    }
    return result


@router.get("/voice/status")
def voice_status() -> dict:
    return {
        "sie": sie_client.status(),
        "demo_transcripts": DEMO_TRANSCRIPTS,
    }
