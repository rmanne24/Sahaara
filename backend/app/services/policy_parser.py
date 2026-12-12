"""Deterministic page-aware insurance policy PDF parser.

Parses OCR page text into structured policy clauses while preserving exact
1-based page numbers, section identifiers, headings, and verbatim source text.
Never invents coverage wording or merges unrelated sections across pages.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

ALLOWED_CLAUSE_TYPES = (
    "coverage",
    "exclusion",
    "waiting_period",
    "limit",
    "documents_required",
    "condition",
    "general",
)

# Numbered section headings:
#   "3.1 Room rent and boarding"
#   "Section 4.2: Pre-hospitalisation"
#   "Clause 5 - Waiting Periods"
NUMBERED_HEADING_RE = re.compile(
    r"^(?:(?:section|clause|article|part)\s+)?(?P<section>\d+(?:\.\d+){0,3})[\s.:\-–—)]+(?P<heading>[A-Za-z][^\n]{2,120})$",
    re.IGNORECASE,
)

# Common unnumbered policy headings (standalone lines without sentence bodies)
COMMON_HEADING_RE = re.compile(
    r"^(?P<heading>(?:coverage|covered\s+expenses|benefits|scope\s+of\s+cover|exclusions?|permanent\s+exclusions?|"
    r"what\s+is\s+not\s+covered|waiting\s+periods?|pre[\s\-]existing\s+diseases?|"
    r"limits?|sub[\s\-]?limits?|room\s+rent(?:\s+(?:limits?|and\s+(?:boarding|icu)))?|icu\s+charges|co[\s\-]?payment|deductible|"
    r"documents\s+required(?:\s+for\s+reimbursement(?:\s+claims?)?)?|claim\s+documents|claim\s+procedure|"
    r"general\s+conditions?|policy\s+conditions?|terms\s+and\s+conditions|pre[\s\-]?hospitalisation|"
    r"post[\s\-]?hospitalisation|ambulance\s+charges|day\s+care\s+procedures?|definitions?))\s*[:\-–—]?\s*$",
    re.IGNORECASE,
)

CLAUSE_TYPE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("exclusion", ("exclusion", "excluded", "not covered", "shall not be liable", "not payable")),
    ("waiting_period", ("waiting period", "pre-existing", "months from", "initial waiting", "30 days")),
    ("documents_required", ("documents required", "claim form", "cancelled cheque", "original bills", "discharge summary", "submit")),
    ("limit", ("sub-limit", "sublimit", "up to", "per day", "maximum", "deductible", "co-payment", "copay", "proportionate deduction", "sum insured")),
    ("coverage", ("coverage", "covered", "payable", "indemnify", "hospitalisation expenses", "reimburse", "ambulance", "icu", "day care")),
    ("condition", ("condition", "notice of claim", "intimation", "disclosure", "grace period", "renewal", "arbitration")),
)

DEFAULT_CHUNK_WORDS = 200
DEFAULT_OVERLAP_WORDS = 30
MIN_MEANINGFUL_CHARS = 30
MIN_MEANINGFUL_WORDS = 5


@dataclass
class ParsedPolicyClause:
    section: str
    heading: str
    text: str
    page: int
    clause_type: str = "general"
    keywords: str = ""


@dataclass
class PolicyParseResult:
    clauses: list[ParsedPolicyClause] = field(default_factory=list)
    has_meaningful_content: bool = False
    reason: str | None = None


def classify_clause_type(heading: str, text: str) -> str:
    combined = f"{heading}\n{text}".lower()
    for clause_type, keywords in CLAUSE_TYPE_RULES:
        if any(kw in combined for kw in keywords):
            return clause_type
    return "general"


def _extract_keywords(heading: str, text: str) -> str:
    tokens = re.findall(r"[a-z0-9]{3,}", f"{heading} {text}".lower())
    seen: list[str] = []
    for tok in tokens:
        if tok not in seen:
            seen.append(tok)
        if len(seen) >= 16:
            break
    return " ".join(seen)


def _chunk_long_text(
    text: str,
    max_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[str]:
    """Split only sections exceeding max_words into overlapping word chunks."""
    cleaned = text.strip()
    words = cleaned.split()
    if len(words) <= max_words:
        return [cleaned] if cleaned else []
    step = max(1, max_words - overlap_words)
    chunks: list[str] = []
    for start in range(0, len(words), step):
        chunk = " ".join(words[start : start + max_words]).strip()
        if chunk:
            chunks.append(chunk)
        if start + max_words >= len(words):
            break
    return chunks


def _parse_page_sections(page_text: str, page_num: int) -> list[tuple[str, str, str]]:
    """Split a single page into (section, heading, body_text) tuples."""
    lines = [line.rstrip() for line in page_text.splitlines()]
    sections: list[tuple[str, str, list[str]]] = []
    current_section: str | None = None
    current_heading: str | None = None
    current_lines: list[str] = []

    def _flush() -> None:
        nonlocal current_section, current_heading, current_lines
        body = "\n".join(current_lines).strip()
        if body:
            sec = current_section or f"p{page_num}.{len(sections) + 1}"
            head = current_heading or f"Page {page_num} policy wording"
            sections.append((sec, head, [body]))
        current_section = None
        current_heading = None
        current_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current_lines and current_lines[-1] != "":
                current_lines.append("")
            continue

        num_match = NUMBERED_HEADING_RE.match(stripped)
        if num_match:
            _flush()
            current_section = num_match.group("section").strip()
            current_heading = num_match.group("heading").strip().rstrip(".:-")
            continue

        head_match = COMMON_HEADING_RE.match(stripped)
        if head_match and len(stripped) <= 90:
            _flush()
            current_section = f"p{page_num}.{len(sections) + 1}"
            current_heading = head_match.group("heading").strip().rstrip(".:-")
            continue

        current_lines.append(stripped)

    _flush()

    # If no headings were found on this page, split on blank-line paragraphs
    if len(sections) == 1 and sections[0][1] == f"Page {page_num} policy wording":
        raw_body = sections[0][2][0]
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw_body) if p.strip()]
        if len(paragraphs) > 1:
            return [
                (f"p{page_num}.{idx}", f"Page {page_num} policy wording", para)
                for idx, para in enumerate(paragraphs, start=1)
            ]

    return [(sec, head, parts[0]) for sec, head, parts in sections]


def parse_policy_pages(
    pages: list[str] | None,
    fallback_text: str = "",
    *,
    max_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> PolicyParseResult:
    """Parse 1-based OCR pages into structured ParsedPolicyClause items."""
    page_list = pages if pages else ([fallback_text] if fallback_text else [])
    combined_alpha_words = re.findall(r"[A-Za-z]{2,}", "\n".join(page_list))
    combined_chars = sum(len(p.strip()) for p in page_list)
    if combined_chars < MIN_MEANINGFUL_CHARS or len(combined_alpha_words) < MIN_MEANINGFUL_WORDS:
        return PolicyParseResult(
            clauses=[],
            has_meaningful_content=False,
            reason="The uploaded policy did not contain enough readable text to extract clauses.",
        )

    parsed: list[ParsedPolicyClause] = []
    for page_num, page_text in enumerate(page_list, start=1):
        if not page_text or not page_text.strip():
            continue
        for section, heading, body in _parse_page_sections(page_text, page_num):
            chunks = _chunk_long_text(body, max_words=max_words, overlap_words=overlap_words)
            for chunk_idx, chunk_text in enumerate(chunks, start=1):
                if len(chunk_text.strip()) < 15:
                    continue
                sec_label = section if len(chunks) == 1 else f"{section} ({chunk_idx}/{len(chunks)})"
                clause_type = classify_clause_type(heading, chunk_text)
                parsed.append(
                    ParsedPolicyClause(
                        section=sec_label[:30],
                        heading=heading[:200],
                        text=chunk_text,
                        page=page_num,
                        clause_type=clause_type if clause_type in ALLOWED_CLAUSE_TYPES else "general",
                        keywords=_extract_keywords(heading, chunk_text)[:400],
                    )
                )

    if not parsed:
        return PolicyParseResult(
            clauses=[],
            has_meaningful_content=False,
            reason="No policy clauses could be extracted from the uploaded document.",
        )

    return PolicyParseResult(clauses=parsed, has_meaningful_content=True, reason=None)
