"""Deterministic natural-language understanding for voice claim intake.

The transcript is parsed for the hospitalisation intent and only the facts that
are actually present in the sentence. Anything below the confidence threshold is
returned as a suggestion for the senior to confirm or edit.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from app.services.extraction import parse_date

INTENT_KEYWORDS = {
    "reimbursement": (
        "reimbursement",
        "reimburse",
        "claim",
        "insurance",
        "policy",
        "money back",
        "settle",
    ),
    "hospitalisation": (
        "hospital",
        "admitted",
        "admission",
        "discharge",
        "operation",
        "surgery",
        "treatment",
    ),
}

RELATIVE_DAYS = {
    "today": 0,
    "yesterday": 1,
    "day before yesterday": 2,
}

DEMO_TRANSCRIPTS = {
    "en": (
        "I was discharged from Sunrise Hospital yesterday. "
        "I need help preparing my health insurance reimbursement claim."
    ),
    "te": (
        "నిన్న సన్‌రైజ్ హాస్పిటల్ నుండి డిశ్చార్జ్ అయ్యాను. "
        "నా హెల్త్ ఇన్సూరెన్స్ రీయింబర్స్‌మెంట్ క్లెయిమ్ సిద్ధం చేయడంలో సహాయం కావాలి."
    ),
    "hi": (
        "कल मैं सनराइज़ अस्पताल से डिस्चार्ज हुआ हूँ। "
        "मेरा हेल्थ इंश्योरेंस रीइम्बर्समेंट क्लेम तैयार करने में मदद चाहिए।"
    ),
}


def detect_language(text: str) -> str:
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    return "en"


def parse_intake(transcript: str, today: date | None = None) -> dict:
    today = today or date.today()
    lowered = transcript.lower()
    language = detect_language(transcript)

    hospital = None
    patterns = (
        r"(?i:from|at|in)\s+(?i:the\s+)?([A-Z][A-Za-z0-9&.'\-]*(?:\s+[A-Z][A-Za-z0-9&.'\-]*){0,4})\s+(?i:hospital|nursing home|clinic)",
    )
    for pattern in patterns:
        match = re.search(pattern, transcript)
        if match:
            hospital = match.group(1).strip()
            break

    discharge_date = None
    for phrase, offset in RELATIVE_DAYS.items():
        if phrase in lowered:
            discharge_date = today - timedelta(days=offset)
            break
    if discharge_date is None:
        explicit = re.search(
            r"(?:discharged on|discharge date)\s+(\d{1,2}[\s/\-.][A-Za-z0-9]{2,12}[\s/\-.]\d{2,4})",
            transcript,
            flags=re.IGNORECASE,
        )
        if explicit:
            discharge_date = parse_date(explicit.group(1))

    intents = [
        intent
        for intent, keywords in INTENT_KEYWORDS.items()
        if any(word in lowered for word in keywords)
    ]
    # Devanagari / Telugu script intents
    if re.search(r"రీయింబర్స్‌మెంట్|రీయింబర్స్‌మెంట|క్లెయిమ్", transcript):
        intents.append("reimbursement")
    if re.search(r"ఆసుపత్రి|హాస్పిటల్|డిశ్చార్జ్|అడ్మిట్", transcript):
        intents.append("hospitalisation")
    if re.search(r"हॉस्पिटल|अस्पताल|डिस्चार्ज|भर्ती", transcript):
        intents.append("hospitalisation")
    if re.search(r"रीइम्बर्समेंट|क्लेम|दावा", transcript):
        intents.append("reimbursement")

    confidence = 0.55
    if hospital:
        confidence += 0.2
    if discharge_date:
        confidence += 0.15
    if "reimbursement" in intents:
        confidence += 0.08

    return {
        "language": language,
        "intents": sorted(set(intents)),
        "hospital_name": hospital,
        "discharge_date": discharge_date.isoformat() if discharge_date else None,
        "claim_type": "reimbursement" if "reimbursement" in intents else "unknown",
        "confidence": round(min(confidence, 0.96), 2),
        "summary": transcript.strip()[:400],
        "needs_confirmation": True,
    }
