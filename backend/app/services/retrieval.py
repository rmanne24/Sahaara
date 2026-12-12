"""Two-stage policy retrieval: hybrid lexical + SIE embeddings, then SIE rerank.

When SIE credentials are absent the same interface runs entirely on the
deterministic lexical scorer, which is labelled `lexical_fallback` in every
response so the caller never implies a semantic search happened.
"""
from __future__ import annotations

import math
import re

from sqlalchemy.orm import Session

from app.models import Claim, Document, PolicyClause
from app.services.policy_content import UNSUPPORTED_TOPICS, UNSUPPORTED_TOPIC_SYNONYMS
from app.services.sie import sie_client, vector_similarity

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "do", "does", "did", "i", "my", "me",
    "we", "our", "you", "your", "of", "for", "to", "in", "on", "at", "and", "or", "if",
    "what", "how", "much", "many", "this", "that", "it", "be", "can", "will", "would",
    "should", "please", "tell", "about", "with", "from", "under", "any", "there", "have",
    "has", "get", "covered", "cover", "policy", "according", "does", "say",
}


def tokenize(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in STOPWORDS and len(token) > 1
    ]


def lexical_score(query_tokens: list[str], clause: PolicyClause) -> float:
    haystack = f"{clause.heading} {clause.keywords} {clause.text}".lower()
    tokens = set(tokenize(haystack))
    keywords = set(k.strip() for k in clause.keywords.lower().split() if k.strip())
    score = 0.0
    for token in set(query_tokens):
        if token in keywords:
            score += 2.2
        elif token in tokens:
            score += 1.0
        elif any(token in word for word in tokens if len(word) > 4):
            score += 0.35
    # phrase-level bonus for multi word intents such as "room rent"
    for phrase in ("room rent", "waiting period", "cashless", "documents required", "co-payment"):
        if phrase in " ".join(query_tokens) and phrase.split()[0] in keywords:
            score += 1.5
    return score


def _ensure_embeddings(db: Session, clauses: list[PolicyClause]) -> bool:
    if not sie_client.is_configured:
        return False
    missing = [c for c in clauses if not c.embedding]
    if missing:
        vectors = sie_client.encode([f"{c.heading}. {c.text}" for c in missing])
        if not vectors:
            return False
        for clause, vector in zip(missing, vectors, strict=True):
            clause.embedding = vector
        db.commit()
    return True


def index_policy_clauses(db: Session, claim: Claim) -> dict:
    """Build the retrieval index (SIE embeddings when available)."""
    clauses = claim.policy_clauses
    semantic = _ensure_embeddings(db, clauses)
    return {
        "clauses": len(clauses),
        "semantic_index": semantic,
        "mode": "sie_embeddings" if semantic else "lexical_fallback",
    }


_INTENT_PATTERNS: list[tuple[str, tuple[str, ...], dict[str, float]]] = [
    (
        "waiting_period",
        (
            r"\bwaiting\s+period\b",
            r"\bwaiting\b",
            r"\bpre[-\s]?existing\b",
            r"\binitial\s+period\b",
            r"\b30\s+days\b",
            r"\bcool(?:ing)?[-\s]?off\b",
        ),
        {"waiting_period": 1.2, "condition": 0.5},
    ),
    (
        "exclusion",
        (
            r"\bexclud(?:e|ed|es|ing)\b",
            r"\bexclusion(?:s)?\b",
            r"\bnot\s+(?:covered|payable|included)\b",
            r"\bdisallowed\b",
            r"\bcosmetic\b",
            r"\bdental\b",
            r"\bmaternity\b",
            r"\bpregnancy\b",
        ),
        {"exclusion": 1.2, "coverage": 0.5, "condition": 0.4},
    ),
    (
        "limit",
        (
            r"\blimit(?:s|ed)?\b",
            r"\bsub[-\s]?limit(?:s)?\b",
            r"\bcap(?:ped)?\b",
            r"\bmaximum\b",
            r"\bup\s+to\b",
            r"\bper\s+day\b",
            r"\broom\s+rent\b",
            r"\bicu\b",
            r"\bco[-\s]?pay(?:ment)?\b",
            r"\bproportionate\b",
            r"\bhow\s+much\b",
        ),
        {"limit": 1.2, "condition": 0.5, "coverage": 0.3},
    ),
    (
        "documents_required",
        (
            r"\bdocument(?:s|ation)?\b",
            r"\brequired\b",
            r"\bsubmit\b",
            r"\bsubmission\b",
            r"\bclaim\s+form\b",
            r"\bdischarge\s+summary\b",
            r"\boriginal\s+bills?\b",
            r"\bcheque\b",
            r"\breimbursement\b",
        ),
        {"documents_required": 1.2, "condition": 0.5},
    ),
    (
        "coverage",
        (
            r"\bcover(?:ed|age|s)?\b",
            r"\bpayable\b",
            r"\beligible\b",
            r"\bincluded\b",
            r"\bpre[-\s]?hospitali[sz]ation\b",
            r"\bpost[-\s]?hospitali[sz]ation\b",
            r"\bambulance\b",
            r"\bday\s?care\b",
        ),
        {"coverage": 1.0, "condition": 0.4, "limit": 0.3},
    ),
    (
        "condition",
        (
            r"\bcondition(?:s)?\b",
            r"\bnotice\b",
            r"\bnotify\b",
            r"\bintimation\b",
            r"\bdeadline\b",
            r"\bwithin\b",
        ),
        {"condition": 1.0},
    ),
]


def _detect_clause_type_boosts(query: str) -> dict[str, float]:
    lowered = query.lower()
    boosts: dict[str, float] = {}
    for _intent, patterns, weights in _INTENT_PATTERNS:
        if any(re.search(pattern, lowered) for pattern in patterns):
            for clause_type, weight in weights.items():
                if weight > boosts.get(clause_type, 0.0):
                    boosts[clause_type] = weight
    return boosts


def _eligible_clauses(claim: Claim) -> tuple[list[PolicyClause], dict[str, Document]]:
    docs_by_id = {d.id: d for d in (getattr(claim, "documents", None) or [])}
    all_clauses = list(claim.policy_clauses)

    def _is_active_processed_policy(doc_id: str | None) -> bool:
        if doc_id is None:
            return False
        doc = docs_by_id.get(doc_id)
        if doc is None:
            return False
        return doc.doc_type == "policy" and doc.status == "processed"

    has_parsed_pdf = any(
        c.source == "parsed_pdf" and _is_active_processed_policy(c.document_id)
        for c in all_clauses
    )

    eligible: list[PolicyClause] = []
    for clause in all_clauses:
        if clause.source == "parsed_pdf":
            # Orphaned parsed-PDF clauses (e.g., document_id=None after deletion) must not be retrieved
            if not _is_active_processed_policy(clause.document_id):
                continue
        else:
            if has_parsed_pdf:
                continue
            if clause.document_id is not None and not _is_active_processed_policy(clause.document_id):
                continue
        eligible.append(clause)
    return eligible, docs_by_id


def retrieve_policy_clauses(
    db: Session, claim: Claim, query: str, top_k: int = 3
) -> list[dict]:
    clauses, docs_by_id = _eligible_clauses(claim)
    if not clauses:
        return []
    query_tokens = tokenize(query)
    lowered = query.lower()
    matched_topics = [topic for topic in UNSUPPORTED_TOPICS if topic in lowered]
    matched_synonyms: list[str] = []
    if matched_topics:
        for topic in matched_topics:
            matched_synonyms.extend(UNSUPPORTED_TOPIC_SYNONYMS.get(topic, (topic,)))
        topical = [
            c
            for c in clauses
            if any(
                syn in f"{c.heading} {c.keywords} {c.text}".lower()
                for syn in matched_synonyms
            )
        ]
        if not topical:
            return []
        for syn in matched_synonyms:
            for tok in tokenize(syn):
                if tok not in query_tokens:
                    query_tokens.append(tok)

    type_boosts = _detect_clause_type_boosts(query)
    scored: list[dict] = []
    embeddings_ready = _ensure_embeddings(db, clauses)
    query_vector = None
    if embeddings_ready:
        vectors = sie_client.encode([query], is_query=True)
        query_vector = vectors[0] if vectors else None

    for clause in clauses:
        lexical = lexical_score(query_tokens, clause)
        synonym_bonus = 0.0
        if matched_synonyms:
            clause_blob = f"{clause.heading} {clause.keywords} {clause.text}".lower()
            if any(syn in clause_blob for syn in matched_synonyms):
                synonym_bonus = 1.2
        semantic = 0.0
        if query_vector and clause.embedding:
            semantic = max(0.0, vector_similarity(query_vector, clause.embedding))
        base_score = lexical + synonym_bonus + semantic * 3.0
        if base_score <= 0:
            continue
        intent_boost = type_boosts.get(clause.clause_type, 0.0)
        scored.append(
            {
                "clause": clause,
                "lexical": lexical,
                "semantic": semantic,
                "base_score": base_score,
                "intent_boost": intent_boost,
                "score": base_score + intent_boost,
                "retrieval_method": "hybrid_sie" if semantic else "lexical",
            }
        )

    if not scored:
        return []
    best_base = max(entry["base_score"] for entry in scored)
    if best_base < 2.0:
        return []
    min_base = max(1.0, best_base * 0.35)
    relevant = [entry for entry in scored if entry["base_score"] >= min_base]
    relevant.sort(key=lambda entry: entry["score"], reverse=True)
    shortlist = relevant[: max(top_k * 2, 4)]
    results: list[dict] = []
    for entry in shortlist:
        clause = entry["clause"]
        doc = docs_by_id.get(clause.document_id) if clause.document_id else None
        results.append(
            {
                "id": clause.id,
                "document_id": clause.document_id,
                "document_name": doc.original_filename if doc else None,
                "clause_type": clause.clause_type,
                "source": clause.source,
                "section": clause.section,
                "heading": clause.heading,
                "text": clause.text,
                "page": clause.page,
                "simple": clause.simple_explanation,
                "score": round(entry["score"], 3),
                "base_score": round(entry["base_score"], 3),
                "retrieval_method": entry["retrieval_method"],
            }
        )
    return results


def _parse_optional_number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def rerank_policy_results(query: str, candidates: list[dict], top_k: int = 3) -> tuple[list[dict], str]:
    """Stage two reranking. Returns (results, method)."""
    if not candidates:
        return [], "none"
    if sie_client.is_configured:
        reranked = sie_client.score(
            query,
            [{"id": c["id"], "text": f"{c['heading']}. {c['text']}"} for c in candidates],
        )
        if reranked:
            by_id = {c["id"]: c for c in candidates}
            matched: list[tuple[tuple[int, int, float, int], dict, float | None]] = []
            for idx, entry in enumerate(reranked):
                cid = entry.get("id")
                if cid not in by_id:
                    continue
                clause_cand = by_id[cid]
                base = clause_cand.get("base_score", clause_cand.get("score", 0.0))
                strong_tier = 0 if (isinstance(base, (int, float)) and base >= 2.0) else 1
                score = _parse_optional_number(entry.get("score"))
                rank = _parse_optional_number(entry.get("rank"))
                if score is not None:
                    sort_key = (strong_tier, 0, -score, idx)
                elif rank is not None:
                    sort_key = (strong_tier, 1, rank, idx)
                else:
                    sort_key = (strong_tier, 2, 0.0, idx)
                matched.append((sort_key, clause_cand, score))

            matched.sort(key=lambda item: item[0])
            ordered: list[dict] = []
            for _key, clause, score in matched:
                if score is not None:
                    clause = {**clause, "rerank_score": round(score, 4)}
                ordered.append(clause)
            if ordered:
                top_rerank = ordered[0].get("rerank_score")
                if isinstance(top_rerank, (int, float)) and top_rerank > 0:
                    ordered = [
                        ordered[0],
                        *[
                            item
                            for item in ordered[1:]
                            if isinstance(item.get("rerank_score"), (int, float))
                            and item["rerank_score"] >= 0
                        ],
                    ]
                return ordered[:top_k], "sie_rerank"
    return candidates[:top_k], "score_order_fallback"


def build_citations(clauses: list[dict]) -> list[dict]:
    return [
        {
            "clause_id": clause["id"],
            "document_id": clause.get("document_id"),
            "document_name": clause.get("document_name"),
            "clause_type": clause.get("clause_type", "general"),
            "source": clause.get("source", "seed_template"),
            "section": clause["section"],
            "heading": clause["heading"],
            "page": clause["page"],
            "quote": clause["text"],
        }
        for clause in clauses
    ]


def confidence_from(clauses: list[dict]) -> float:
    if not clauses:
        return 0.0
    top = clauses[0]
    base = top.get("rerank_score")
    if base is not None:
        # cross-encoder logits are unbounded; numerically stable sigmoid
        x = float(base)
        if x >= 0:
            sig = 1.0 / (1.0 + math.exp(-x))
        else:
            exp_x = math.exp(x)
            sig = exp_x / (1.0 + exp_x)
        return round(sig, 2)
    return round(min(0.94, 0.55 + top.get("score", 0) / 12), 2)
