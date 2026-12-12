"""Deterministic claim readiness evaluation.

An LLM never produces the score. Every point is earned by a documented check:
documents present (40), document readability (15), core fields extracted (25) and
consistency of the extracted facts (20). Issues carry actions the UI can render.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import re

from sqlalchemy.orm import Session

from app.models import Claim, ExtractedField

REQUIRED_DOCUMENTS = ("policy", "discharge_summary", "hospital_bill", "bank_details")
RECOMMENDED_DOCUMENTS = ("prescription", "investigation_report")

REQUIRED_FIELDS = {
    "claimant_name": {
        "en": "patient name",
        "te": "రోగి పేరు",
        "hi": "मरीज़ का नाम",
    },
    "policy_number": {
        "en": "policy number",
        "te": "పాలసీ నంబర్",
        "hi": "पॉलिसी नंबर",
    },
    "hospital_name": {
        "en": "hospital name",
        "te": "ఆసుపత్రి పేరు",
        "hi": "अस्पताल का नाम",
    },
    "admission_date": {
        "en": "admission date",
        "te": "అడ్మిషన్ తేదీ",
        "hi": "भर्ती की तारीख",
    },
    "discharge_date": {
        "en": "discharge date",
        "te": "డిశ్చార్జ్ తేదీ",
        "hi": "छुट्टी की तारीख",
    },
    "bill_amount": {
        "en": "bill amount",
        "te": "బిల్లు మొత్తం",
        "hi": "बिल की राशि",
    },
}

MENTIONABLE_DOCS = set(REQUIRED_DOCUMENTS) | set(RECOMMENDED_DOCUMENTS) | {"other"}

DOC_LABELS = {
    "policy": {
        "en": "insurance policy",
        "te": "ఇన్సూరెన్స్ పాలసీ",
        "hi": "बीमा पॉलिसी",
    },
    "discharge_summary": {
        "en": "discharge summary",
        "te": "డిశ్చార్జ్ సమ్మరీ",
        "hi": "डिस्चार्ज सारांश",
    },
    "hospital_bill": {
        "en": "hospital bill",
        "te": "ఆసుపత్రి బిల్లు",
        "hi": "अस्पताल का बिल",
    },
    "prescription": {
        "en": "prescription",
        "te": "ప్రిస్క్రిప్షన్",
        "hi": "डॉक्टर का पर्चा",
    },
    "investigation_report": {
        "en": "investigation report",
        "te": "పరీక్ష నివేదిక",
        "hi": "जाँच रिपोर्ट",
    },
    "bank_details": {
        "en": "bank details",
        "te": "బ్యాంకు వివరాలు",
        "hi": "बैंक विवरण",
    },
    "other": {
        "en": "document",
        "te": "పత్రం",
        "hi": "दस्तावेज़",
    },
}

STAGE_LABELS = {
    1: {"en": "Your hospital visit", "te": "మీ ఆసుపత్రి సందర్శన", "hi": "आपका अस्पताल में भर्ती होना"},
    2: {"en": "Documents", "te": "పత్రాలు", "hi": "दस्तावेज़"},
    3: {"en": "Verification", "te": "ధృవీకరణ", "hi": "सत्यापन"},
    4: {"en": "Final review", "te": "చివరి సమీక్ష", "hi": "अंतिम समीक्षा"},
    5: {"en": "Claim pack", "te": "క్లెయిమ్ ప్యాక్", "hi": "क्लेम पैक"},
}


def _issue(
    code: str,
    severity: str,
    title: dict,
    message: dict,
    action_label: dict,
    route: str,
    document_id: str | None = None,
) -> dict:
    return {
        "code": code,
        "severity": severity,
        "title": title,
        "message": message,
        "action_label": action_label,
        "route": route,
        "document_id": document_id,
    }


def _documents_of_type(claim: Claim, doc_type: str) -> list:
    return [d for d in claim.documents if d.doc_type == doc_type]


def _field_values(claim: Claim, field_name: str) -> list[ExtractedField]:
    return [
        f
        for f in claim.fields
        if f.field_name == field_name and f.status != "rejected"
    ]


HONORIFICS_RE = re.compile(r"^(?:mr|mrs|ms|smt|shri|dr)\.?\s+", re.IGNORECASE)


def _describe_values(values: list[tuple[str, str]]) -> str:
    return ", ".join(f"{value} ({doc})" for value, doc in values)


def _normalise_for_comparison(field_name: str, value: str) -> str:
    cleaned = re.sub(r"\s+", " ", value.strip())
    if not cleaned:
        return ""
    if field_name == "claimant_name":
        cleaned = HONORIFICS_RE.sub("", cleaned)
        cleaned = re.sub(r"[.,]", "", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip().lower()
    if field_name == "hospital_name":
        cleaned = cleaned.replace("&", " and ")
        cleaned = re.sub(r"[.,]", "", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip().lower()
    if field_name == "policy_number":
        return re.sub(r"[\s\-/]+", "", cleaned.upper())
    if field_name == "bill_amount":
        try:
            return f"{float(cleaned):.2f}"
        except ValueError:
            return cleaned.lower()
    return cleaned.lower()


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def evaluate_claim(db: Session, claim: Claim) -> dict:
    docs = list(claim.documents)
    issues: list[dict] = []

    present_types = {d.doc_type for d in docs if d.status != "failed"}
    missing_required = [t for t in REQUIRED_DOCUMENTS if t not in present_types]
    unreadable = [d for d in docs if d.quality == "unreadable" or d.status == "failed"]
    low_quality = [d for d in docs if d.quality == "low" and d not in unreadable]

    doc_ratio = 1 - (len(missing_required) / len(REQUIRED_DOCUMENTS))

    required_present = [d for d in docs if d.doc_type in REQUIRED_DOCUMENTS]
    if required_present:
        good = len([d for d in required_present if d.quality == "good"])
        partial = len([d for d in required_present if d.quality == "low"])
        readable_ratio = min(1.0, (good + partial * 0.5) / len(required_present))
    else:
        readable_ratio = 0.0

    # --- required fields ---------------------------------------------------
    field_sources: dict[str, str] = {}
    for field_name in REQUIRED_FIELDS:
        rows = _field_values(claim, field_name)
        if rows:
            best = max(rows, key=lambda f: f.confidence)
            field_sources[field_name] = best.value
        elif getattr(claim, field_name, None) not in (None, ""):
            field_sources[field_name] = str(getattr(claim, field_name))
    field_ratio = len(field_sources) / len(REQUIRED_FIELDS)
    missing_fields = [f for f in REQUIRED_FIELDS if f not in field_sources]

    # --- conflicts ---------------------------------------------------------
    conflicts: list[dict] = []
    for field_name in (
        "admission_date",
        "discharge_date",
        "bill_amount",
        "claimant_name",
        "hospital_name",
        "policy_number",
    ):
        rows = [row for row in _field_values(claim, field_name) if row.value and row.value.strip()]
        by_doc: dict[str, list[ExtractedField]] = {}
        for row in rows:
            by_doc.setdefault(row.document_id, []).append(row)
        if len(by_doc) < 2:
            continue

        per_doc_rows = [
            max(doc_rows, key=lambda r: (r.status == "confirmed", r.confidence))
            for doc_rows in by_doc.values()
        ]
        has_confirmed = any(r.status == "confirmed" for r in per_doc_rows)
        comparable_rows = (
            [r for r in per_doc_rows if r.status != "needs_verification"]
            if has_confirmed
            else per_doc_rows
        )
        normalised_keys = {
            _normalise_for_comparison(field_name, row.value) for row in comparable_rows
        } - {""}
        if len(normalised_keys) > 1:
            values = sorted({row.value.strip() for row in comparable_rows})
            detail = [
                (row.value, row.document.original_filename if row.document else "document")
                for row in comparable_rows
            ]
            conflicts.append(
                {
                    "field": field_name,
                    "values": values,
                    "sources": [
                        {
                            "document_id": row.document_id,
                            "document_name": row.document.original_filename if row.document else "",
                            "value": row.value,
                            "confidence": row.confidence,
                            "status": row.status,
                        }
                        for row in comparable_rows
                    ],
                }
            )
            if field_name == "admission_date":
                issues.append(
                    _issue(
                        "conflicting_admission_dates",
                        "blocking",
                        {"en": "Your dates do not match", "te": "మీ తేదీలు సరిపోలడం లేదు", "hi": "आपकी तारीखें मेल नहीं खातीं"},
                        {
                            "en": (
                                "Your discharge summary and a hospital bill show different admission dates "
                                f"({_describe_values(detail)}). Please check which date is correct."
                            ),
                            "te": (
                                "మీ డిశ్చార్జ్ సమ్మరీ మరియు ఆసుపత్రి బిల్లులో అడ్మిషన్ తేదీలు వేరుగా ఉన్నాయి "
                                f"({_describe_values(detail)}). ఏ తేదీ సరైనదో చెక్ చేయండి."
                            ),
                            "hi": (
                                "डिस्चार्ज सारांश और अस्पताल बिल में भर्ती की तारीखें अलग हैं "
                                f"({_describe_values(detail)}). कृपया देखें कौन सी तारीख सही है।"
                            ),
                        },
                        {"en": "Confirm hospital dates", "te": "ఆసుపత్రి తేదీలను నిర్ధారించండి", "hi": "अस्पताल की तारीखें पुष्टि करें"},
                        "/app/claim",
                    )
                )
            elif field_name == "discharge_date":
                issues.append(
                    _issue(
                        "conflicting_discharge_dates",
                        "attention",
                        {"en": "Discharge dates differ", "te": "డిశ్చార్జ్ తేదీలు వేరుగా ఉన్నాయి", "hi": "छुट्टी की तारीखें अलग हैं"},
                        {
                            "en": f"Two documents show different discharge dates ({_describe_values(detail)}). Please confirm the right one.",
                            "te": f"రెండు పత్రాలలో డిశ్చార్జ్ తేదీలు వేరుగా ఉన్నాయి ({_describe_values(detail)}). సరైనది నిర్ధారించండి.",
                            "hi": f"दो दस्तावेज़ों में छुट्टी की तारीखें अलग हैं ({_describe_values(detail)}). सही तारीख पुष्टि करें।",
                        },
                        {"en": "Confirm dates", "te": "తేదీలు నిర్ధారించండి", "hi": "तारीखें पुष्टि करें"},
                        "/app/claim",
                    )
                )
            elif field_name == "bill_amount":
                issues.append(
                    _issue(
                        "conflicting_bill_amounts",
                        "attention",
                        {"en": "Bill amounts do not match", "te": "బిల్లు మొత్తాలు సరిపోలడం లేదు", "hi": "बिल की राशि मेल नहीं खाती"},
                        {
                            "en": f"The bills show different total amounts ({_describe_values(detail)}). Please confirm the final amount.",
                            "te": f"బిల్లులలో మొత్తాలు వేరుగా ఉన్నాయి ({_describe_values(detail)}). తుది మొత్తాన్ని నిర్ధారించండి.",
                            "hi": f"बिलों में कुल राशि अलग है ({_describe_values(detail)}). अंतिम राशि पुष्टि करें।",
                        },
                        {"en": "Confirm bill amount", "te": "బిల్లు మొత్తం నిర్ధారించండి", "hi": "बिल राशि पुष्टि करें"},
                        "/app/claim",
                    )
                )
            elif field_name == "claimant_name":
                issues.append(
                    _issue(
                        "conflicting_claimant_names",
                        "attention",
                        {"en": "Patient names differ", "te": "రోగి పేర్లు వేరుగా ఉన్నాయి", "hi": "मरीज़ के नाम अलग हैं"},
                        {
                            "en": f"Different patient names were read across documents ({_describe_values(detail)}). Please confirm the right spelling.",
                            "te": f"పత్రాలలో వేర్వేరు రోగి పేర్లు కనిపించాయి ({_describe_values(detail)}). సరైన పేరు నిర్ధారించండి.",
                            "hi": f"दस्तावेज़ों में मरीज़ के अलग-अलग नाम हैं ({_describe_values(detail)}). सही नाम की पुष्टि करें।",
                        },
                        {"en": "Confirm patient name", "te": "రోగి పేరు నిర్ధారించండి", "hi": "मरीज़ का नाम पुष्टि करें"},
                        "/app/claim",
                    )
                )
            elif field_name == "hospital_name":
                issues.append(
                    _issue(
                        "conflicting_hospital_names",
                        "attention",
                        {"en": "Hospital names differ", "te": "ఆసుపత్రి పేర్లు వేరుగా ఉన్నాయి", "hi": "अस्पताल के नाम अलग हैं"},
                        {
                            "en": f"Documents mention different hospital names ({_describe_values(detail)}). Please confirm which hospital treated the patient.",
                            "te": f"పత్రాలలో వేర్వేరు ఆసుపత్రి పేర్లు ఉన్నాయి ({_describe_values(detail)}). సరైన ఆసుపత్రిని నిర్ధారించండి.",
                            "hi": f"दस्तावेज़ों में अलग-अलग अस्पताल के नाम हैं ({_describe_values(detail)}). सही अस्पताल की पुष्टि करें।",
                        },
                        {"en": "Confirm hospital name", "te": "ఆసుపత్రి పేరు నిర్ధారించండి", "hi": "अस्पताल का नाम पुष्टि करें"},
                        "/app/claim",
                    )
                )
            elif field_name == "policy_number":
                issues.append(
                    _issue(
                        "conflicting_policy_numbers",
                        "attention",
                        {"en": "Policy numbers do not match", "te": "పాలసీ నంబర్లు సరిపోలడం లేదు", "hi": "पॉलिसी नंबर मेल नहीं खाते"},
                        {
                            "en": f"Documents list different policy numbers ({_describe_values(detail)}). Please verify the policy number.",
                            "te": f"పత్రాలలో వేర్వేరు పాలసీ నంబర్లు ఉన్నాయి ({_describe_values(detail)}). సరైన పాలసీ నంబర్‌ను నిర్ధారించండి.",
                            "hi": f"दस्तावेज़ों में अलग-अलग पॉलिसी नंबर हैं ({_describe_values(detail)}). सही पॉलिसी नंबर सत्यापित करें।",
                        },
                        {"en": "Confirm policy number", "te": "పాలసీ నంబర్ నిర్ధారించండి", "hi": "पॉलिसी नंबर पुष्टि करें"},
                        "/app/claim",
                    )
                )

    # --- date ordering & bill date checks ---------------------------------
    admission_dt = _parse_iso_date(field_sources.get("admission_date"))
    discharge_dt = _parse_iso_date(field_sources.get("discharge_date"))
    if admission_dt and discharge_dt and discharge_dt < admission_dt:
        stay_sources = [
            {
                "document_id": row.document_id,
                "document_name": row.document.original_filename if row.document else "",
                "value": f"{row.field_name}: {row.value}",
            }
            for row in (*_field_values(claim, "admission_date"), *_field_values(claim, "discharge_date"))
        ]
        conflicts.append(
            {
                "field": "stay_date_order",
                "values": [admission_dt.isoformat(), discharge_dt.isoformat()],
                "sources": stay_sources,
            }
        )
        issues.append(
            _issue(
                "invalid_stay_dates",
                "blocking",
                {"en": "Discharge date is before admission", "te": "డిశ్చార్జ్ తేదీ అడ్మిషన్ కంటే ముందుంది", "hi": "छुट्टी की तारीख भर्ती से पहले है"},
                {
                    "en": (
                        f"The discharge date ({discharge_dt.isoformat()}) is earlier than the admission date "
                        f"({admission_dt.isoformat()}). Please check and correct the hospital dates."
                    ),
                    "te": (
                        f"డిశ్చార్జ్ తేదీ ({discharge_dt.isoformat()}) అడ్మిషన్ తేదీ ({admission_dt.isoformat()}) కంటే ముందుగా ఉంది. "
                        "దయచేసి తేదీలను సరిచేయండి."
                    ),
                    "hi": (
                        f"छुट्टी की तारीख ({discharge_dt.isoformat()}) भर्ती की तारीख ({admission_dt.isoformat()}) से पहले है। "
                        "कृपया तारीखें जाँचें और सुधारें।"
                    ),
                },
                {"en": "Confirm hospital dates", "te": "ఆసుపత్రి తేదీలను నిర్ధారించండి", "hi": "अस्पताल की तारीखें पुष्टि करें"},
                "/app/claim",
            )
        )

    bill_date_rows = [
        row for row in _field_values(claim, "bill_date") if row.value and row.value.strip()
    ]
    selected_bill_date = (
        max(bill_date_rows, key=lambda r: (r.status == "confirmed", r.confidence))
        if bill_date_rows
        else None
    )
    bill_dt = _parse_iso_date(selected_bill_date.value) if selected_bill_date else None
    if selected_bill_date and selected_bill_date.status != "confirmed":
        if bill_dt and admission_dt and bill_dt < admission_dt:
            issues.append(
                _issue(
                    "bill_date_before_admission",
                    "attention",
                    {"en": "Bill date is before admission", "te": "బిల్లు తేదీ అడ్మిషన్ కంటే ముందుంది", "hi": "बिल की तारीख भर्ती से पहले है"},
                    {
                        "en": (
                            f"The bill date ({bill_dt.isoformat()}) is earlier than the admission date "
                            f"({admission_dt.isoformat()}). Please confirm this bill belongs to this stay."
                        ),
                        "te": (
                            f"బిల్లు తేదీ ({bill_dt.isoformat()}) అడ్మిషన్ తేదీ ({admission_dt.isoformat()}) కంటే ముందుగా ఉంది. "
                            "ఈ బిల్లు ఈ ఆసుపత్రి సందర్శనకు సంబంధించినదేనా నిర్ధారించండి."
                        ),
                        "hi": (
                            f"बिल की तारीख ({bill_dt.isoformat()}) भर्ती की तारीख ({admission_dt.isoformat()}) से पहले है। "
                            "कृपया पुष्टि करें कि यह बिल इसी भर्ती का है।"
                        ),
                    },
                    {"en": "Review bill details", "te": "బిల్లు వివరాలను చూడండి", "hi": "बिल विवरण देखें"},
                    "/app/claim",
                    document_id=selected_bill_date.document_id,
                )
            )
        elif bill_dt and discharge_dt and (bill_dt - discharge_dt).days > 90:
            issues.append(
                _issue(
                    "bill_date_far_after_discharge",
                    "attention",
                    {"en": "Bill date is much later than discharge", "te": "బిల్లు తేదీ డిశ్చార్జ్ తర్వాత చాలా ఆలస్యంగా ఉంది", "hi": "बिल की तारीख छुट्टी के बहुत बाद की है"},
                    {
                        "en": (
                            f"The bill date ({bill_dt.isoformat()}) is more than 90 days after discharge "
                            f"({discharge_dt.isoformat()}). Please confirm it is for the same hospital stay."
                        ),
                        "te": (
                            f"బిల్లు తేదీ ({bill_dt.isoformat()}) డిశ్చార్జ్ ({discharge_dt.isoformat()}) తర్వాత 90 రోజులకు పైగా ఉంది. "
                            "అదే చికిత్సకు సంబంధించినదా నిర్ధారించండి."
                        ),
                        "hi": (
                            f"बिल की तारीख ({bill_dt.isoformat()}) छुट्टी ({discharge_dt.isoformat()}) के 90 दिन से अधिक बाद की है। "
                            "कृपया पुष्टि करें।"
                        ),
                    },
                    {"en": "Review bill details", "te": "బిల్లు వివరాలను చూడండి", "hi": "बिल विवरण देखें"},
                    "/app/claim",
                    document_id=selected_bill_date.document_id,
                )
            )

    unverified = [
        f
        for f in claim.fields
        if f.status == "needs_verification" and f.field_name in REQUIRED_FIELDS
    ]
    consistency_ratio = 1.0
    if conflicts:
        consistency_ratio -= 0.35 * len(conflicts)
    if unverified:
        consistency_ratio -= min(0.3, 0.1 * len(unverified))
    consistency_ratio = max(0.0, consistency_ratio)

    # --- missing / unreadable document issues -----------------------------
    for doc_type in missing_required:
        labels = DOC_LABELS[doc_type]
        if doc_type == "bank_details":
            issues.append(
                _issue(
                    "missing_bank_details",
                    "blocking",
                    {"en": "Bank details are missing", "te": "బ్యాంకు వివరాలు లేవు", "hi": "बैंक विवरण नहीं है"},
                    {
                        "en": "We still need your bank details so the insurer knows where to send the money. A cancelled cheque or passbook photo works.",
                        "te": "డబ్బు ఎక్కడికి పంపాలో తెలియడానికి మీ బ్యాంకు వివరాలు కావాలి. రద్దు చేసిన చెక్ లేదా పాస్‌బుక్ ఫోటో సరిపోతుంది.",
                        "hi": "पैसा कहाँ भेजना है, इसके लिए बैंक विवरण चाहिए। रद्द चेक या पासबुक की फोटो पर्याप्त है।",
                    },
                    {"en": "Add bank details", "te": "బ్యాంకు వివరాలు జోడించండి", "hi": "बैंक विवरण जोड़ें"},
                    "/app/documents?upload=bank_details",
                )
            )
        else:
            issues.append(
                _issue(
                    f"missing_{doc_type}",
                    "blocking",
                    {"en": f"Please add your {labels['en']}", "te": f"మీ {labels['te']} జోడించండి", "hi": f"अपना {labels['hi']} जोड़ें"},
                    {
                        "en": f"Your {labels['en']} has not been uploaded yet. This document is needed for a reimbursement claim.",
                        "te": f"మీ {labels['te']} ఇంకా అప్‌లోడ్ చేయలేదు. రీయింబర్స్‌మెంట్ క్లెయిమ్‌కు ఇది అవసరం.",
                        "hi": f"आपका {labels['hi']} अभी अपलोड नहीं हुआ है। प्रतिपूर्ति दावे के लिए यह ज़रूरी है।",
                    },
                    {
                        "en": f"Upload {labels['en']}",
                        "te": f"{labels['te']} అప్‌లోడ్ చేయండి",
                        "hi": f"{labels['hi']} अपलोड करें",
                    },
                    f"/app/documents?upload={doc_type}",
                )
            )

    for doc in unreadable:
        labels = DOC_LABELS.get(doc.doc_type, DOC_LABELS["other"])
        issues.append(
            _issue(
                "unreadable_document",
                "blocking",
                {"en": "A document is hard to read", "te": "ఒక పత్రం చదవడం కష్టం", "hi": "एक दस्तावेज़ पढ़ना कठिन है"},
                {
                    "en": f"Your {labels['en']} could not be read clearly. Please upload a clearer picture taken in good light.",
                    "te": f"మీ {labels['te']} స్పష్టంగా చదవలేకపోయాము. మంచి వెలుతురులో మళ్లీ ఫోటో తీసి అప్‌లోడ్ చేయండి.",
                    "hi": f"आपका {labels['hi']} साफ़ नहीं पढ़ा जा सका। अच्छी रोशनी में नई फोटो अपलोड करें।",
                },
                {"en": "Upload a clearer copy", "te": "స్పష్టమైన కాపీ అప్‌లోడ్ చేయండి", "hi": "साफ़ कॉपी अपलोड करें"},
                f"/app/documents?upload={doc.doc_type}&replace={doc.id}",
                document_id=doc.id,
            )
        )

    for field_name in missing_fields:
        if any(issue["code"].startswith("missing_") for issue in issues):
            break
        labels = REQUIRED_FIELDS[field_name]
        issues.append(
            _issue(
                "missing_field",
                "attention",
                {"en": f"We still need your {labels['en']}", "te": f"మీ {labels['te']} ఇంకా కావాలి", "hi": f"आपका {labels['hi']} अभी चाहिए"},
                {
                    "en": f"The {labels['en']} is not visible in the documents received so far. You can add it yourself.",
                    "te": f"ఇప్పటివరకు వచ్చిన పత్రాలలో {labels['te']} కనిపించలేదు. మీరు స్వయంగా జోడించవచ్చు.",
                    "hi": f"अब तक मिले दस्तावेज़ों में {labels['hi']} नहीं दिख रहा। आप इसे स्वयं जोड़ सकते हैं।",
                },
                {"en": "Review claim information", "te": "క్లెయిమ్ వివరాలు చూడండి", "hi": "दावे की जानकारी देखें"},
                "/app/claim",
            )
        )

    for field in unverified[:3]:
        labels = REQUIRED_FIELDS.get(field.field_name, {"en": field.field_name, "te": field.field_name, "hi": field.field_name})
        issues.append(
            _issue(
                "low_confidence_field",
                "attention",
                {"en": "Please check one detail", "te": "ఒక వివరం చెక్ చేయండి", "hi": "एक विवरण जाँचें"},
                {
                    "en": f"'{field.value}' was read as the {labels['en']}, but we are not fully sure. Please confirm it.",
                    "te": f"'{field.value}' ను {labels['te']}గా చదివాము, కానీ పూర్తి నిశ్చయం లేదు. దయచేసి నిర్ధారించండి.",
                    "hi": f"'{field.value}' को {labels['hi']} के रूप में पढ़ा गया, पर पूरा भरोसा नहीं है। कृपया पुष्टि करें।",
                },
                {"en": "Confirm this detail", "te": "ఈ వివరం నిర్ధారించండి", "hi": "यह विवरण पुष्टि करें"},
                "/app/claim",
                document_id=field.document_id,
            )
        )

    base_score = round(
        45 * doc_ratio + 20 * readable_ratio + 20 * field_ratio + 15 * consistency_ratio
    )
    blocking_count = len([i for i in issues if i["severity"] == "blocking"])
    # Every open blocking issue deducts 8 points (capped at 20) so a claim cannot
    # look "almost ready" while an unreadable bill or missing document remains.
    penalty = min(20, 8 * blocking_count)
    score = int(max(0, min(100, base_score - penalty)))

    if score >= 90 and not blocking_count:
        band = "ready"
    elif score >= 70 and not blocking_count:
        band = "nearly_ready"
    elif score >= 35:
        band = "in_progress"
    else:
        band = "getting_started"

    packs = list(claim.packs)
    if packs:
        stage = 5
    elif not claim.documents and not claim.discharge_date:
        stage = 1
    elif missing_required or unreadable:
        stage = 2
    elif conflicts or unverified or missing_fields:
        stage = 3
    else:
        stage = 4

    caregiver_links = [
        link
        for link in claim.caregiver_links
        if link.status == "active"
    ]
    pending_invites = [link for link in claim.caregiver_links if link.status == "pending"]

    checks = [
        {
            "id": "documents",
            "label": {"en": "Documents received", "te": "పత్రాలు అందాయి", "hi": "दस्तावेज़ मिले"},
            "status": "passed" if not missing_required else "failed",
            "detail": {"en": f"{len(REQUIRED_DOCUMENTS) - len(missing_required)} of {len(REQUIRED_DOCUMENTS)} required", "te": f"అవసరమైన {len(REQUIRED_DOCUMENTS)}లో {len(REQUIRED_DOCUMENTS) - len(missing_required)}", "hi": f"आवश्यक {len(REQUIRED_DOCUMENTS)} में से {len(REQUIRED_DOCUMENTS) - len(missing_required)}"},
            "weight": 45,
            "earned": round(45 * doc_ratio, 1),
        },
        {
            "id": "readability",
            "label": {"en": "Documents readable", "te": "పత్రాలు చదవగలిగేవి", "hi": "दस्तावेज़ पढ़ने योग्य"},
            "status": "passed" if not unreadable else "failed",
            "detail": {"en": "All readable" if not unreadable else f"{len(unreadable)} need a clearer copy", "te": "అన్నీ స్పష్టంగా ఉన్నాయి" if not unreadable else f"{len(unreadable)}కి స్పష్టమైన కాపీ కావాలి", "hi": "सभी साफ़ हैं" if not unreadable else f"{len(unreadable)} की साफ़ कॉपी चाहिए"},
            "weight": 20,
            "earned": round(20 * readable_ratio, 1),
        },
        {
            "id": "fields",
            "label": {"en": "Key details found", "te": "ముఖ్య వివరాలు దొరికాయి", "hi": "मुख्य विवरण मिले"},
            "status": "passed" if not missing_fields else "attention",
            "detail": {"en": f"{len(field_sources)} of {len(REQUIRED_FIELDS)}", "te": f"{len(REQUIRED_FIELDS)}లో {len(field_sources)}", "hi": f"{len(REQUIRED_FIELDS)} में से {len(field_sources)}"},
            "weight": 20,
            "earned": round(20 * field_ratio, 1),
        },
        {
            "id": "consistency",
            "label": {"en": "Details agree", "te": "వివరాలు సరిపోతున్నాయి", "hi": "विवरण मेल खाते हैं"},
            "status": "passed" if not conflicts and not unverified else "attention",
            "detail": {"en": "No conflicts" if not conflicts else f"{len(conflicts)} to confirm", "te": "భేదాలు లేవు" if not conflicts else f"{len(conflicts)} నిర్ధారించాలి", "hi": "कोई अंतर नहीं" if not conflicts else f"{len(conflicts)} पुष्टि करें"},
            "weight": 15,
            "earned": round(15 * consistency_ratio, 1),
        },
    ]

    issues.sort(key=lambda i: 0 if i["severity"] == "blocking" else 1)

    return {
        "claim_id": claim.id,
        "score": score,
        "base_score": base_score,
        "penalty": penalty,
        "band": band,
        "stage": stage,
        "stage_label": STAGE_LABELS[stage],
        "checks": checks,
        "issues": issues,
        "missing_documents": [
            {"doc_type": t, "label": DOC_LABELS[t], "route": f"/app/documents?upload={t}"}
            for t in missing_required
        ],
        "unreadable_documents": [
            {
                "document_id": d.id,
                "doc_type": d.doc_type,
                "label": DOC_LABELS.get(d.doc_type, DOC_LABELS["other"]),
                "filename": d.original_filename,
            }
            for d in unreadable
        ],
        "low_quality_documents": [
            {
                "document_id": d.id,
                "doc_type": d.doc_type,
                "label": DOC_LABELS.get(d.doc_type, DOC_LABELS["other"]),
                "filename": d.original_filename,
            }
            for d in low_quality
        ],
        "conflicts": conflicts,
        "unverified_fields": [
            {
                "field": f.field_name,
                "value": f.value,
                "document_id": f.document_id,
                "confidence": f.confidence,
            }
            for f in unverified
        ],
        "required_documents": [
            {
                "doc_type": t,
                "label": DOC_LABELS[t],
                "received": t in present_types,
            }
            for t in REQUIRED_DOCUMENTS
        ],
        "recommended_documents": [
            {"doc_type": t, "label": DOC_LABELS[t], "received": t in present_types}
            for t in RECOMMENDED_DOCUMENTS
        ],
        "caregiver": {
            "active": len(caregiver_links),
            "pending": len(pending_invites),
        },
        "has_pack": len(packs) > 0,
        "documents_total": len(docs),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
