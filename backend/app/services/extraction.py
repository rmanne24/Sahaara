"""Deterministic document classification and field extraction.

Nothing here invents values: every field is only produced when a pattern matches
the document text, and each field keeps the exact quote and page it came from so
a reviewer can verify it.
"""
from __future__ import annotations

import re
from datetime import date, datetime

DOC_TYPES = [
    "policy",
    "discharge_summary",
    "hospital_bill",
    "prescription",
    "investigation_report",
    "bank_details",
    "other",
]

DOC_TYPE_LABELS = {
    "policy": "Insurance policy",
    "discharge_summary": "Discharge summary",
    "hospital_bill": "Hospital bill",
    "prescription": "Prescription",
    "investigation_report": "Investigation report",
    "bank_details": "Bank details",
    "other": "Other document",
}

DOC_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "policy": ("policy number", "sum insured", "policy schedule", "waiting period", "insurer"),
    "discharge_summary": ("discharge summary", "date of admission", "date of discharge", "advised"),
    "hospital_bill": ("bill no", "invoice", "amount payable", "hospital bill", "total amount"),
    "prescription": ("prescription", "rx", "tablet", "dosage", "morning", "night"),
    "investigation_report": ("investigation", "haemoglobin", "report", "lab", "cbc", "ecg"),
    "bank_details": ("account number", "ifsc", "cancelled cheque", "bank", "branch"),
}

FILENAME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "policy": ("policy", "insurance"),
    "discharge_summary": ("discharge", "summary"),
    "hospital_bill": ("bill", "invoice"),
    "prescription": ("prescription", "rx", "medicine"),
    "investigation_report": ("report", "investigation", "lab"),
    "bank_details": ("bank", "cheque", "account", "passbook"),
}

DATE_FORMATS = (
    "%d %B %Y",
    "%d %b %Y",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%B %d, %Y",
)

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(raw: str) -> date | None:
    cleaned = raw.strip().replace(",", " ").replace("  ", " ")
    cleaned = re.sub(r"(\d)(st|nd|rd|th)", r"\1", cleaned)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(raw: str) -> float | None:
    cleaned = re.sub(r"[₹$,\s]", "", raw)
    cleaned = re.sub(r"(?i)rs\.?", "", cleaned)
    cleaned = re.sub(r"(?i)inr", "", cleaned)
    match = re.search(r"\d+(?:\.\d{1,2})?", cleaned)
    if not match:
        return None
    try:
        return round(float(match.group(0)), 2)
    except ValueError:
        return None


def classify_document(text: str, filename: str, declared_type: str | None = None) -> tuple[str, float]:
    """Return (doc_type, confidence). Declared type wins when it is specific."""
    haystack = f"{filename}\n{text}".lower()
    scores: dict[str, int] = {}
    for doc_type, keywords in DOC_TYPE_KEYWORDS.items():
        score = sum(3 for kw in keywords if kw in haystack)
        score += sum(2 for kw in FILENAME_KEYWORDS.get(doc_type, ()) if kw in filename.lower())
        if score:
            scores[doc_type] = score
    if declared_type and declared_type in DOC_TYPES and declared_type != "other":
        return declared_type, 0.9
    if not scores:
        return "other", 0.35
    best = max(scores, key=lambda k: scores[k])
    total = sum(scores.values()) or 1
    return best, round(min(0.95, 0.5 + scores[best] / (total * 2)), 2)


# Label and value can be separated by a colon, a dash or just layout whitespace,
# because PDF tables usually extract as "Bill No SMC/2026/1042".
SEP = r"\s*[:\-]?\s+"

# Only the label words ignore case; the captured value must look like a real value,
# which keeps sentence text such as "hospital bills and receipts" from matching.
FIELD_LABEL_PATTERNS: dict[str, tuple[str, ...]] = {
    "claimant_name": (
        rf"(?i:patient)\s*(?i:name){SEP}(?P<value>[A-Z][A-Za-z .]{{2,60}})",
        rf"(?i:insured)\s*(?i:name){SEP}(?P<value>[A-Z][A-Za-z .]{{2,60}})",
        rf"(?i:name of (?:the )?patient){SEP}(?P<value>[A-Z][A-Za-z .]{{2,60}})",
        rf"(?i:name of (?:the )?insured){SEP}(?P<value>[A-Z][A-Za-z .]{{2,60}})",
    ),
    "policy_number": (
        rf"(?i:policy)\s*(?i:no|number)\.?{SEP}(?P<value>[A-Z0-9/\-]{{5,40}})",
    ),
    "hospital_name": (
        rf"(?i:hospital)\s*(?i:name){SEP}(?P<value>[A-Z][A-Za-z0-9 .,&'\-]{{3,80}})",
        r"(?m)^(?P<value>[A-Z][A-Za-z0-9 .,&'\-]{3,80}?(?:\s+(?:Hospital|Nursing Home|Clinic)))$",
        r"(?i:treated at|admitted to|admitted in)\s+(?P<value>[A-Z][A-Za-z0-9 .,&'\-]{3,80}?)\s*(?i:hospital|nursing home|clinic)",
    ),
    "admission_date": (
        r"(?i:date of admission|admission date|admitted on)\s*[:\-]?\s*(?P<value>\d{1,2}[\s/\-.][A-Za-z0-9]{2,12}[\s/\-.]\d{2,4})",
    ),
    "discharge_date": (
        r"(?i:date of discharge|discharge date|discharged on)\s*[:\-]?\s*(?P<value>\d{1,2}[\s/\-.][A-Za-z0-9]{2,12}[\s/\-.]\d{2,4})",
    ),
    "bill_number": (
        rf"(?i:bill)\s*(?i:no|number)\.?{SEP}(?P<value>[A-Z0-9/\-]{{3,30}})",
        rf"(?i:invoice)\s*(?i:no|number)\.?{SEP}(?P<value>[A-Z0-9/\-]{{3,30}})",
    ),
    "bill_date": (
        r"(?i:bill)\s*(?i:date)\s*[:\-]?\s*(?P<value>\d{1,2}[\s/\-.][A-Za-z0-9]{2,12}[\s/\-.]\d{2,4})",
        r"(?i:invoice)\s*(?i:date)\s*[:\-]?\s*(?P<value>\d{1,2}[\s/\-.][A-Za-z0-9]{2,12}[\s/\-.]\d{2,4})",
    ),
    "bill_amount": (
        rf"(?i:total amount|amount payable|grand total|net amount){SEP}(?P<value>(?i:rs\.?|inr|₹)?\s?[\d,]+(?:\.\d{{1,2}})?)",
    ),
    "diagnosis": (
        rf"(?i:final diagnosis|provisional diagnosis|diagnosis){SEP}(?P<value>[A-Z][A-Za-z0-9 ,()/\-]{{2,120}})",
    ),
    "insurer_name": (
        rf"(?i:insurer|insurance company){SEP}(?P<value>[A-Z][A-Za-z .,&\-]{{3,80}})",
    ),
    "bank_account": (
        rf"(?i:account number|a/c no\.?|account no\.?){SEP}(?P<value>[0-9Xx*]{{6,24}})",
    ),
    "ifsc": (r"(?i:ifsc)(?:\s*(?i:code))?\s*[:\-]?\s*(?P<value>[A-Z]{4}0[A-Z0-9]{6})",),
}

NAME_TRAILING_LABEL = re.compile(
    r"\s{2,}|\s+(?:age|sex|gender|dob|date of birth|opd|ipd|reg(?:istration)?\.?\s*no)\b.*$",
    re.IGNORECASE,
)

FIELD_CONFIDENCE = {
    "claimant_name": 0.9,
    "policy_number": 0.94,
    "hospital_name": 0.86,
    "admission_date": 0.93,
    "discharge_date": 0.93,
    "bill_number": 0.93,
    "bill_date": 0.9,
    "bill_amount": 0.88,
    "diagnosis": 0.82,
    "insurer_name": 0.9,
    "bank_account": 0.92,
    "ifsc": 0.92,
}

DATE_FIELDS = {"admission_date", "discharge_date", "bill_date"}
AMOUNT_FIELDS = {"bill_amount"}


def _normalise(field: str, value: str) -> str | None:
    value = value.strip().strip(".,;:-")
    if field in {"claimant_name", "insurance_company"}:
        value = NAME_TRAILING_LABEL.split(value)[0].strip().strip(".,;:-")
    if field in DATE_FIELDS:
        parsed = parse_date(value)
        return parsed.isoformat() if parsed else None
    if field in AMOUNT_FIELDS:
        amount = parse_amount(value)
        return f"{amount:.2f}" if amount is not None else None
    return re.sub(r"\s{2,}", " ", value)


def extract_fields(
    text: str, pages: list[str] | None = None, quality: str = "good"
) -> list[dict]:
    """Extract fields with quote + page references. Never guesses missing values."""
    if not text.strip():
        return []
    page_texts = pages or [text]
    results: dict[str, dict] = {}
    quality_factor = {"good": 1.0, "low": 0.75, "unreadable": 0.4}.get(quality, 0.8)

    for field, patterns in FIELD_LABEL_PATTERNS.items():
        for pattern in patterns:
            for page_index, page_text in enumerate(page_texts, start=1):
                for match in re.finditer(pattern, page_text):
                    raw = match.group("value")
                    normalised = _normalise(field, raw)
                    if not normalised:
                        continue
                    confidence = round(FIELD_CONFIDENCE[field] * quality_factor, 2)
                    line_start = page_text.rfind("\n", 0, match.start()) + 1
                    line_end = page_text.find("\n", match.end())
                    quote = page_text[line_start : line_end if line_end != -1 else None].strip()
                    candidate = {
                        "field_name": field,
                        "value": normalised,
                        "confidence": confidence,
                        "source_page": page_index,
                        "source_quote": quote[:400],
                        "extractor": "rule_based",
                    }
                    existing = results.get(field)
                    if existing is None or candidate["confidence"] > existing["confidence"]:
                        results[field] = candidate
                    break
    return list(results.values())


def detect_entities_with_sie(text: str, sie_client) -> list[dict]:
    """Optional GLiNER assist through SIE; results still require a text quote."""
    entities = sie_client.extract_entities(
        text, labels=["person", "organization", "date", "money"]
    )
    if not entities:
        return []
    mapping = {"person": "claimant_name", "organization": "hospital_name"}
    found: list[dict] = []
    for entity in entities:
        label = entity.get("label")
        field = mapping.get(label)
        value = str(entity.get("text", "")).strip()
        if not field or not value or value.lower() not in text.lower():
            continue
        found.append(
            {
                "field_name": field,
                "value": value,
                "confidence": round(min(0.85, float(entity.get("score", 0.6))), 2),
                "source_page": 1,
                "source_quote": value[:400],
                "extractor": "sie_gliner",
            }
        )
    return found
