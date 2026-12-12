"""Answer generation.

A configured LLM writes the explanation; otherwise a deterministic grounded
template is used. In both paths the answer is built only from retrieved clauses,
citations are attached, and questions asking for a guarantee of approval are
refused in every language.
"""
from __future__ import annotations

import json
import logging
import math
import re

import httpx

from app.core.config import settings
from app.services.sie import sie_client

logger = logging.getLogger("sahaara.llm")

GUARANTEE_PATTERNS = (
    r"guarantee",
    r"guaranteed",
    r"sure(?:ly)? (?:will|to) (?:be )?(?:approved|paid|reimbursed)",
    r"will (?:my |the )?claim (?:definitely|surely|certainly)",
    r"100\s?%",
    r"approve (?:my|the) claim",
    r"confirm (?:that )?(?:my|the) claim (?:is|will be) approved",
    r"గ్యారంటీ",
    r"तय हो|गारंटी|पक्का",
)

APPROVAL_ASSURANCE_EN = (
    "I cannot promise that a claim will be approved — only the insurer decides that after "
    "reviewing your documents. What I can do is help you prepare a complete, well-organised "
    "claim so nothing is missing. Sahaara never submits a claim on its own; a human reviewer "
    "checks it first."
)
APPROVAL_ASSURANCE_TE = (
    "క్లెయిమ్ ఆమోదం పొందుతుందని నేను హామీ ఇవ్వలేను — పత్రాలను పరిశీలించిన తర్వాత నిర్ణయం ఇన్సూరెర్‌దే. "
    "నేను చేయగలిగినది, ఏమీ మిస్ కాకుండా పూర్తిగా క్లెయిమ్ సిద్ధం చేయడంలో సహాయం చేయడం. "
    "సహారా ఏ క్లెయిమ్‌ను తనంతట తాను సమర్పించదు."
)
APPROVAL_ASSURANCE_HI = (
    "मैं यह वादा नहीं कर सकती कि दावा स्वीकृत हो जाएगा — दस्तावेज़ जाँचने के बाद निर्णय बीमा कंपनी का होता है। "
    "मैं केवल यह मदद कर सकती हूँ कि आपका दावा पूरा और व्यवस्थित हो, कुछ भी छूटे नहीं। "
    "सहारा कोई दावा स्वयं जमा नहीं करता।"
)

NOT_FOUND = {
    "en": (
        "I could not find an answer to this in the policy document you uploaded. "
        "I will not guess about coverage. Please check your policy wording, or call the "
        "insurer's helpline listed on your policy schedule."
    ),
    "te": (
        "మీరు అప్‌లోడ్ చేసిన పాలసీ పత్రంలో ఈ ప్రశ్నకు సమాధానం నాకు కనిపించలేదు. "
        "కవరేజ్ గురించి నేను ఊహించను. దయచేసి మీ పాలసీ పత్రాన్ని చూడండి లేదా ఇన్సూరెర్ హెల్ప్‌లైన్‌కు కాల్ చేయండి."
    ),
    "hi": (
        "आपकी अपलोड की गई पॉलिसी में इस प्रश्न का उत्तर मुझे नहीं मिला। "
        "कवरेज के बारे में मैं अनुमान नहीं लगाऊँगी। कृपया पॉलिसी शब्दावली देखें या बीमा कंपनी के हेल्पलाइन पर कॉल करें।"
    ),
}

NO_POLICY = {
    "en": "I do not have your policy document yet. Upload your insurance policy and I can explain its clauses with the exact page and section.",
    "te": "మీ పాలసీ పత్రం ఇంకా నా దగ్గర లేదు. మీ ఇన్సూరెన్స్ పాలసీని అప్‌లోడ్ చేయండి, అప్పుడు పేజీ మరియు సెక్షన్‌తో వివరించగలను.",
    "hi": "आपकी पॉलिसी अभी मेरे पास नहीं है। बीमा पॉलिसी अपलोड करें, फिर मैं पेज और सेक्शन के साथ समझा सकती हूँ।",
}

FRAMING = {
    "en": "Here is what your policy says",
    "te": "మీ పాలసీలో ఇలా ఉంది",
    "hi": "आपकी पॉलिसी में यह लिखा है",
}

DISCLAIMER = {
    "en": "This is an explanation of your policy wording, not a decision on your claim. Only the insurer can approve a claim.",
    "te": "ఇది మీ పాలసీ పదాల వివరణ మాత్రమే, క్లెయిమ్‌పై నిర్ణయం కాదు. క్లెయిమ్‌ను ఆమోదించగలిగినది ఇన్సూరెర్ మాత్రమే.",
    "hi": "यह आपकी पॉलिसी की शब्दावली की व्याख्या है, दावे पर निर्णय नहीं। दावा केवल बीमा कंपनी ही स्वीकृत कर सकती है।",
}


def is_guarantee_request(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in GUARANTEE_PATTERNS)


def refusal(language: str) -> str:
    return {
        "te": APPROVAL_ASSURANCE_TE,
        "hi": APPROVAL_ASSURANCE_HI,
    }.get(language, APPROVAL_ASSURANCE_EN)


def llm_available() -> bool:
    return settings.LLM_PROVIDER != "demo" and bool(settings.OPENAI_API_KEY)


def _chat(messages: list[dict], temperature: float = 0.2, max_tokens: int = 500) -> str | None:
    if not llm_available():
        return None
    try:
        response = httpx.post(
            f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM call failed: %s", exc)
        return None


LANGUAGE_NAME = {"en": "English", "te": "Telugu", "hi": "Hindi"}


CONFLICT_INTRO = {
    "en": "Your policy records contain conflicting wording on this topic, so I cannot confirm which limit or rule applies:",
    "te": "మీ పాలసీ పత్రాలలో ఈ అంశంపై పరస్పర విరుద్ధమైన నిబంధనలు ఉన్నాయి, కాబట్టి ఏది వర్తిస్తుందో నేను నిర్ధారించలేను:",
    "hi": "आपके पॉलिसी दस्तावेज़ों में इस विषय पर परस्पर विरोधी शर्तें हैं, इसलिए मैं यह पुष्टि नहीं कर सकती कि कौन सी शर्त लागू होगी:",
}

CONFLICT_VERIFY = {
    "en": "Please verify with your insurer which policy wording applies.",
    "te": "దయచేసి ఏ పాలసీ నిబంధన వర్తిస్తుందో మీ ఇన్సూరెర్‌తో నిర్ధారించుకోండి.",
    "hi": "कृपया अपनी बीमा कंपनी से पुष्टि करें कि कौन सी पॉलिसी शर्त लागू होती है।",
}


def _template_answer(question: str, clauses: list[dict], language: str) -> str:
    top = clauses[0]
    simple = (top.get("simple") or {}).get(language) or (top.get("simple") or {}).get("en", "")
    quote = top["text"]
    lines = [
        f"{FRAMING.get(language, FRAMING['en'])} (Section {top['section']}, page {top['page']}):",
        f"\"{quote}\"",
    ]
    if simple:
        lines.append("")
        lines.append(simple)
    lines.append("")
    lines.append(DISCLAIMER.get(language, DISCLAIMER["en"]))
    return "\n".join(lines)


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "to", "of",
    "and", "or", "in", "on", "at", "for", "with", "from", "by", "as", "that", "this",
    "it", "its", "under", "policy", "clause", "section", "page", "document", "per",
    "up", "only", "insurer", "claim", "will", "can", "may", "shall", "has", "have",
    "had", "not", "no", "if", "your", "you", "which", "Rs", "rs", "inr",
}


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) >= 3 and tok not in _STOPWORDS and not tok.isdigit()
    }


def _extract_numbers(text: str, *, strip_refs: bool = False) -> set[str]:
    cleaned = text
    if strip_refs:
        cleaned = re.sub(r"\b(?:section|clause|page)\s+\d+(?:\.\d+)*\b", " ", cleaned, flags=re.I)
    nums: set[str] = set()
    for match in re.findall(r"\d+(?:,\d+)*(?:\.\d+)?", cleaned):
        normalized = match.replace(",", "")
        if "." in normalized:
            normalized = normalized.rstrip("0").rstrip(".") or "0"
        nums.add(normalized)
    return nums


def _has_exclusion_cue(text: str) -> bool:
    lowered = text.lower()
    return any(
        re.search(p, lowered)
        for p in (
            r"\bexclud(?:e|ed|es|ing)\b",
            r"\bexclusion(?:s)?\b",
            r"\bnot\s+(?:covered|payable|eligible|included)\b",
            r"\bdisallowed\b",
            r"\bshall\s+not\s+be\b",
            r"\bno\s+coverage\b",
        )
    )


def _strip_negated_coverage_phrases(text: str) -> str:
    return re.sub(
        r"\b(?:not|never|no|neither|nor|without)\s+(?:be\s+)?(?:covered|payable|eligible|included|reimbursed|reimbursable|coverage)\b",
        " ",
        text.lower(),
    )


def _has_coverage_cue(text: str) -> bool:
    cleaned = _strip_negated_coverage_phrases(text)
    return any(
        re.search(p, cleaned)
        for p in (
            r"\b(?:is|are|be)\s+(?:covered|payable|eligible|included|reimbursed)\b",
            r"\bcover(?:s|ed|age)?\b",
            r"\bpayable\b",
            r"\breimburs(?:e|ed|able|ement)\b",
            r"\bincluded\b",
        )
    )


def _has_condition_cue(text: str) -> bool:
    lowered = text.lower()
    return any(
        re.search(p, lowered)
        for p in (
            r"\bprovided\s+(?:that|they)\b",
            r"\bsubject\s+to\b",
            r"\bcondition(?:s)?\b",
            r"\bunless\b",
            r"\bpre[-\s]?authori[sz](?:ed|ation)\b",
            r"\bintimation\b",
            r"\bwithin\s+\d+\b",
        )
    )


_GENERIC_HEADING_TOKENS = {
    "limit", "limits", "charge", "charges", "expense", "expenses", "benefit", "benefits",
    "period", "periods", "coverage", "exclusion", "exclusions", "condition", "conditions",
    "general", "clause", "clauses", "policy", "day", "days", "month", "months",
}


_BENEFIT_SYNONYM_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("room_rent", (r"\broom\s+rent\b", r"\broom\s+tariff\b", r"\bhospital\s+accommodation\b", r"\bboarding\s+and\s+nursing\b", r"\bbed\s+charges?\b")),
    ("icu", (r"\bicu\b", r"\bintensive\s+care\b")),
    ("pre_post_hosp", (r"\bpre[-\s]?hospitali[sz]ation\b", r"\bpost[-\s]?hospitali[sz]ation\b")),
    ("cataract", (r"\bcataract\b",)),
    ("waiting_period", (r"\bwaiting\s+period\b", r"\bpre[-\s]?existing\b")),
    ("ambulance", (r"\bambulance\b",)),
    ("co_payment", (r"\bco[-\s]?pay(?:ment)?\b",)),
    ("cosmetic", (r"\bcosmetic\b", r"\baesthetic\b")),
    ("dental", (r"\bdental\b",)),
]

_CONDITION_QUALIFIER_PATTERNS: tuple[tuple[str, str], ...] = (
    ("non_metro", r"\bnon[-\s]?metro\b"),
    ("metro", r"\bmetro\s+cit(?:y|ies)\b"),
    ("single_private", r"\bsingle\s+(?:private|ac)\s+room\b"),
    ("shared_room", r"\bshared\s+room\b"),
    ("accident", r"\b(?:due\s+to|caused\s+by|for)\s+(?:an\s+)?accident\b"),
    ("illness", r"\bfor\s+(?:an\s+)?illness\b"),
    ("senior_plan", r"\bsenior\s+plan\b"),
)


def _benefit_category(clause: dict) -> str | None:
    heading = (clause.get("heading") or "").lower()
    text = (clause.get("text") or "").lower()
    for target in (heading, f"{heading} {text}"):
        for category, patterns in _BENEFIT_SYNONYM_PATTERNS:
            if any(re.search(p, target) for p in patterns):
                return category
    return None


def _conditional_qualifier(clause: dict) -> str | None:
    combined = f"{clause.get('heading', '')} {clause.get('text', '')}".lower()
    for label, pattern in _CONDITION_QUALIFIER_PATTERNS:
        if re.search(pattern, combined):
            return label
    return None


def _detect_conflict_pairs(clauses: list[dict]) -> list[tuple[dict, dict]]:
    """Return pairs of clauses that contradict on the same benefit/topic."""
    pairs: list[tuple[dict, dict]] = []
    for i, a in enumerate(clauses):
        for b in clauses[i + 1 :]:
            if a.get("id") and a.get("id") == b.get("id"):
                continue
            cat_a = _benefit_category(a)
            cat_b = _benefit_category(b)
            if cat_a and cat_b:
                if cat_a != cat_b:
                    continue
            else:
                a_head = _content_tokens(a.get("heading", "")) - _GENERIC_HEADING_TOKENS
                b_head = _content_tokens(b.get("heading", "")) - _GENERIC_HEADING_TOKENS
                if a_head and b_head and not (a_head & b_head):
                    continue
                same_section = bool(a.get("section") and a.get("section") == b.get("section"))
                same_type = (
                    a.get("clause_type") not in (None, "general")
                    and a.get("clause_type") == b.get("clause_type")
                )
                a_tokens = _content_tokens(f"{a.get('heading', '')} {a.get('text', '')}") - _GENERIC_HEADING_TOKENS
                b_tokens = _content_tokens(f"{b.get('heading', '')} {b.get('text', '')}") - _GENERIC_HEADING_TOKENS
                shared = a_tokens & b_tokens
                if not (same_section or (same_type and len(shared) >= 2) or (a_head & b_head and len(shared) >= 2)):
                    continue

            qual_a = _conditional_qualifier(a)
            qual_b = _conditional_qualifier(b)
            if qual_a and qual_b and qual_a != qual_b:
                continue

            nums_a = _extract_numbers(a.get("text", ""), strip_refs=True)
            nums_b = _extract_numbers(b.get("text", ""), strip_refs=True)
            if nums_a and nums_b and nums_a != nums_b:
                pairs.append((a, b))
                continue
            if _has_exclusion_cue(a.get("text", "")) != _has_exclusion_cue(b.get("text", "")):
                pairs.append((a, b))
    return pairs


def _detect_conflict(clauses: list[dict]) -> bool:
    return bool(_detect_conflict_pairs(clauses))


def _parse_structured_response(raw: str) -> dict | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    status = parsed.get("status")
    answer = parsed.get("answer")
    claims = parsed.get("claims")
    if status not in {"supported", "not_found", "conflict"}:
        return None
    if not isinstance(answer, str) or not answer.strip():
        return None
    if claims is None:
        claims = []
    if not isinstance(claims, list):
        return None
    return {"status": status, "answer": answer.strip(), "claims": claims}


_HEDGING_PATTERNS = (
    r"\bcould not find\b",
    r"\bnot found in\b",
    r"\bnot mentioned in\b",
    r"\bcannot determine\b",
    r"\bno information\b",
    r"\bdoes not (?:mention|state|specify)\b",
)


def verify_policy_answer(
    raw_response: str, clauses: list[dict], language: str
) -> dict:
    """Conservatively verify a structured LLM policy response against retrieved clauses."""
    parsed = _parse_structured_response(raw_response)
    if parsed is None:
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "openai_unverified",
            "verification_status": "malformed_json",
            "cited_clause_ids": [],
        }

    status = parsed["status"]
    answer = parsed["answer"]
    if status == "not_found":
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "openai",
            "verification_status": "not_found",
            "cited_clause_ids": [],
        }

    # For non-English answers, translation fidelity against English policy clauses
    # cannot be deterministically verified without another LLM; fail closed.
    if language != "en":
        return _unverified_result(language, "non_english_unverified")

    if status == "supported" and any(re.search(p, answer.lower()) for p in _HEDGING_PATTERNS):
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "openai_unverified",
            "verification_status": "hedged_supported",
            "cited_clause_ids": [],
        }

    claims = parsed["claims"]
    if not claims:
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "openai_unverified",
            "verification_status": "missing_claims",
            "cited_clause_ids": [],
        }

    by_id = {c["id"]: c for c in clauses if c.get("id")}
    cited_ids: list[str] = []
    all_quote_texts: list[str] = []

    for claim in claims:
        if not isinstance(claim, dict):
            return _unverified_result(language, "invalid_claim_shape")
        statement = claim.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            return _unverified_result(language, "empty_statement")

        raw_ids = claim.get("clause_ids")
        if raw_ids is None and isinstance(claim.get("clause_id"), str):
            raw_ids = [claim["clause_id"]]
        raw_quotes = claim.get("quotes")
        if raw_quotes is None and isinstance(claim.get("quote"), str):
            raw_quotes = [claim["quote"]]

        if not isinstance(raw_ids, list) or not raw_ids or not isinstance(raw_quotes, list) or not raw_quotes:
            return _unverified_result(language, "missing_evidence_refs")

        referenced_clauses: list[dict] = []
        for cid in raw_ids:
            if not isinstance(cid, str) or cid not in by_id:
                return _unverified_result(language, "unknown_clause_id")
            referenced_clauses.append(by_id[cid])
            if cid not in cited_ids:
                cited_ids.append(cid)

        norm_clause_texts = [_normalize_ws(c.get("text", "")) for c in referenced_clauses]
        verified_quotes: list[str] = []
        for q in raw_quotes:
            if not isinstance(q, str):
                return _unverified_result(language, "invalid_quote_type")
            nq = _normalize_ws(q)
            if not nq:
                return _unverified_result(language, "empty_quote")
            matched_clause = next(
                (ct for ct in norm_clause_texts if nq in ct and (len(nq) >= 10 or nq == ct)),
                None,
            )
            if matched_clause is None:
                return _unverified_result(language, "quote_mismatch")
            verified_quotes.append(nq)
            all_quote_texts.append(nq)

        combined_quote = " ".join(verified_quotes)
        stmt_nums = _extract_numbers(statement, strip_refs=True)
        quote_nums = _extract_numbers(combined_quote, strip_refs=True)
        if not stmt_nums.issubset(quote_nums):
            return _unverified_result(language, "unsupported_number_in_claim")

        if _has_exclusion_cue(statement) and not (
            _has_exclusion_cue(combined_quote)
            or any(c.get("clause_type") == "exclusion" for c in referenced_clauses)
        ):
            return _unverified_result(language, "unsupported_exclusion")

        if _has_coverage_cue(statement) and not _has_exclusion_cue(statement):
            if not _has_coverage_cue(combined_quote) or all(
                c.get("clause_type") == "exclusion" for c in referenced_clauses
            ):
                return _unverified_result(language, "unsupported_coverage")

        if _has_condition_cue(statement) and not any(
            _has_condition_cue(c.get("text", "")) or c.get("clause_type") == "condition"
            for c in referenced_clauses
        ):
            return _unverified_result(language, "unsupported_condition")

        stmt_tokens = _content_tokens(statement)
        evidence_tokens = _content_tokens(
            combined_quote + " " + " ".join(c.get("heading", "") for c in referenced_clauses)
        )
        if stmt_tokens:
            overlap = len(stmt_tokens & evidence_tokens)
            min_overlap = min(len(stmt_tokens), max(1, math.ceil(len(stmt_tokens) * 0.4)))
            if overlap < min_overlap:
                return _unverified_result(language, "unrelated_claim_to_quote")

    cited_clauses = [by_id[cid] for cid in cited_ids]
    evidence_pool = " ".join(
        f"{c.get('text', '')} {(c.get('simple') or {}).get(language, '')}" for c in cited_clauses
    )
    answer_nums = _extract_numbers(answer, strip_refs=True)
    evidence_nums = _extract_numbers(evidence_pool, strip_refs=True)
    if not answer_nums.issubset(evidence_nums):
        return _unverified_result(language, "unsupported_number_in_answer")

    # Verify the complete final answer itself against cited evidence
    if _has_exclusion_cue(answer) and not any(
        _has_exclusion_cue(c.get("text", "")) or c.get("clause_type") == "exclusion"
        for c in cited_clauses
    ):
        return _unverified_result(language, "unsupported_exclusion_in_answer")

    if _has_coverage_cue(answer) and not _has_exclusion_cue(answer):
        if not any(_has_coverage_cue(c.get("text", "")) for c in cited_clauses) or all(
            c.get("clause_type") == "exclusion" for c in cited_clauses
        ):
            return _unverified_result(language, "unsupported_coverage_in_answer")

    if _has_condition_cue(answer) and not any(
        _has_condition_cue(c.get("text", "")) or c.get("clause_type") == "condition"
        for c in cited_clauses
    ):
        return _unverified_result(language, "unsupported_condition_in_answer")

    safe_answer_connectives = {
        "states", "state", "says", "while", "however", "also", "please", "verify",
        "confirm", "check", "applicable", "wording", "unclear", "decides", "claims",
        "reader", "pdf", "both", "conflict", "conflicting", "ambiguity", "different",
        "differing", "between", "sets", "applies", "apply",
    }
    verified_pool_tokens = _content_tokens(
        evidence_pool
        + " "
        + " ".join(c.get("heading", "") for c in cited_clauses)
        + " "
        + " ".join(c.get("document_name") or "" for c in cited_clauses)
        + " "
        + " ".join(
            c.get("statement", "") for c in claims if isinstance(c, dict) and isinstance(c.get("statement"), str)
        )
    )
    answer_tokens = _content_tokens(answer) - safe_answer_connectives
    unsupported_answer_tokens = answer_tokens - verified_pool_tokens
    if unsupported_answer_tokens:
        return _unverified_result(language, "unsupported_facts_in_answer")

    if _detect_conflict(clauses) and status != "conflict":
        return _unverified_result(language, "unacknowledged_conflict")

    if status == "conflict":
        cited_conflicts = _detect_conflict_pairs(cited_clauses)
        if not cited_conflicts:
            return _unverified_result(language, "no_actual_conflict")
        conflict_doc_ids = {
            c.get("document_id")
            for pair in cited_conflicts
            for c in pair
            if c.get("document_id")
        }
        doc_names = {
            c.get("document_name")
            for pair in cited_conflicts
            for c in pair
            if c.get("document_name")
        }
        if len(conflict_doc_ids) >= 2:
            if len(doc_names) < 2 or not all(name in answer for name in doc_names):
                return _unverified_result(language, "conflict_missing_document_names")
        elif doc_names and not all(name in answer for name in doc_names):
            return _unverified_result(language, "conflict_missing_document_names")

        # Ensure the conflict answer actually presents the differing numeric terms when numbers differ
        for ca, cb in cited_conflicts:
            na = _extract_numbers(ca.get("text", ""), strip_refs=True)
            nb = _extract_numbers(cb.get("text", ""), strip_refs=True)
            diff_nums = (na ^ nb)
            if diff_nums and not diff_nums.issubset(answer_nums):
                return _unverified_result(language, "conflict_missing_differing_terms")

    return {
        "answer": answer,
        "grounded": True,
        "refused_guarantee": False,
        "provider": "openai",
        "verification_status": status,
        "cited_clause_ids": cited_ids,
    }


def _unverified_result(language: str, reason: str) -> dict:
    return {
        "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
        "grounded": False,
        "refused_guarantee": False,
        "provider": "openai_unverified",
        "verification_status": reason,
        "cited_clause_ids": [],
    }


def build_policy_prompt(question: str, clauses: list[dict], language: str) -> str:
    blocks: list[str] = []
    for c in clauses:
        doc_name = c.get("document_name") or "Uploaded policy"
        doc_id = c.get("document_id") or "legacy"
        clause_type = c.get("clause_type") or "general"
        blocks.append(
            f"[clause_id: {c['id']} | Document: {doc_name} | document_id: {doc_id} | "
            f"clause_type: {clause_type} | Section {c['section']}, page {c['page']}] "
            f"{c['heading']}: {c['text']}"
        )
    context = "\n\n".join(blocks)
    return (
        "You explain an Indian health-insurance policy to a senior citizen in simple language, "
        f"in {LANGUAGE_NAME.get(language, 'English')}. Use ONLY the clauses provided. "
        "Never promise that a claim will be approved. Never add coverage that is not in the text. "
        "Different uploaded documents may represent different policy versions, riders, addenda, "
        "or other documents. Do not assume that the newest document is authoritative, and do not "
        "silently merge conflicting clauses. If documents conflict and their relationship cannot "
        "be established from the text, set status to \"conflict\", explain the ambiguity with each "
        "document name, and ask the user to verify the applicable policy wording. "
        "If the provided clauses do not answer the question, set status to \"not_found\" with claims=[]. "
        "Return ONLY valid JSON matching:\n"
        '{"status": "supported"|"not_found"|"conflict", "answer": "...", '
        '"claims": [{"statement": "...", "clause_ids": ["..."], "quotes": ["exact verbatim quote"]}]}\n'
        "In answer, write at most five short sentences, mention the section number, then add one line "
        "reminding the reader that only the insurer decides claims.\n\n"
        f"Policy clauses:\n{context}\n\nQuestion: {question}"
    )


def generate_policy_answer(
    question: str, clauses: list[dict], language: str, has_policy: bool = True
) -> dict:
    language = language if language in {"en", "te", "hi"} else "en"
    if is_guarantee_request(question):
        return {
            "answer": refusal(language),
            "grounded": True,
            "refused_guarantee": True,
            "provider": "guardrail",
        }
    if not has_policy:
        return {
            "answer": NO_POLICY.get(language, NO_POLICY["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
        }
    if not clauses:
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
        }

    prompt = build_policy_prompt(question, clauses, language)
    raw = _chat(
        [
            {"role": "system", "content": "You are Sahaara, a careful, warm claims companion."},
            {"role": "user", "content": prompt},
        ]
    )
    if raw:
        return verify_policy_answer(raw, clauses, language)

    conflict_pairs = _detect_conflict_pairs(clauses)
    if conflict_pairs:
        return _template_conflict_answer(clauses, conflict_pairs, language)

    top = clauses[0]
    if not (top.get("id") and _normalize_ws(top.get("text", "")) and top.get("section")):
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
        }
    return {
        "answer": _template_answer(question, clauses, language),
        "grounded": True,
        "refused_guarantee": False,
        "provider": "demo_template",
        "cited_clause_ids": [top["id"]],
    }


def _template_conflict_answer(
    clauses: list[dict], conflict_pairs: list[tuple[dict, dict]], language: str
) -> dict:
    conflict_ids = {c.get("id") for pair in conflict_pairs for c in pair if c.get("id")}
    conflicting = [c for c in clauses if c.get("id") in conflict_ids]
    if len(conflicting) < 2 or any(
        not (c.get("id") and _normalize_ws(c.get("text", "")) and c.get("section"))
        for c in conflicting
    ):
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
            "cited_clause_ids": [],
        }

    distinct_doc_ids = {c.get("document_id") for c in conflicting if c.get("document_id")}
    if len(distinct_doc_ids) >= 2 and any(not c.get("document_name") for c in conflicting):
        return {
            "answer": NOT_FOUND.get(language, NOT_FOUND["en"]),
            "grounded": False,
            "refused_guarantee": False,
            "provider": "demo",
            "cited_clause_ids": [],
        }

    lines = [CONFLICT_INTRO.get(language, CONFLICT_INTRO["en"]), ""]
    for c in conflicting:
        doc_label = c.get("document_name") or "Uploaded policy"
        lines.append(
            f"- {doc_label} (Section {c['section']}, page {c.get('page', 1)}): \"{_normalize_ws(c['text'])}\""
        )
    lines.append("")
    lines.append(CONFLICT_VERIFY.get(language, CONFLICT_VERIFY["en"]))
    lines.append(DISCLAIMER.get(language, DISCLAIMER["en"]))
    return {
        "answer": "\n".join(lines),
        "grounded": True,
        "refused_guarantee": False,
        "provider": "demo_template",
        "verification_status": "conflict",
        "cited_clause_ids": [c["id"] for c in conflicting],
    }


def explain_next_action(next_action: dict, language: str) -> str:
    """Optional LLM rewording of the deterministic next action."""
    if not llm_available():
        return next_action["message"].get(language) or next_action["message"]["en"]
    prompt = (
        f"Rewrite this guidance for a senior citizen in {LANGUAGE_NAME.get(language, 'English')} "
        "in one warm sentence. Do not add new facts or promises.\n\n"
        f"{next_action['message'].get('en')}"
    )
    answer = _chat([{"role": "user", "content": prompt}], max_tokens=120)
    return answer or next_action["message"].get(language) or next_action["message"]["en"]


def service_status() -> dict:
    return {
        "provider": settings.OPENAI_MODEL if llm_available() else "demo_template",
        "mode": "live" if llm_available() else "demo",
        "configured": llm_available(),
        "missing": [] if llm_available() else ["OPENAI_API_KEY"],
        "sie": sie_client.status(),
    }
