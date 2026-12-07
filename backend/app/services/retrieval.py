"""Two-stage policy retrieval: hybrid lexical + SIE embeddings, then SIE rerank.

When SIE credentials are absent the same interface runs entirely on the
deterministic lexical scorer, which is labelled `lexical_fallback` in every
response so the caller never implies a semantic search happened.
"""
from __future__ import annotations

import math
import re

from sqlalchemy.orm import Session

from app.models import Claim, PolicyClause
from app.services.policy_content import UNSUPPORTED_TOPICS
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


def retrieve_policy_clauses(
    db: Session, claim: Claim, query: str, top_k: int = 3
) -> list[dict]:
    clauses = claim.policy_clauses
    if not clauses:
        return []
    query_tokens = tokenize(query)
    lowered = query.lower()
    if any(topic in lowered for topic in UNSUPPORTED_TOPICS):
        # Explicitly unsupported topic: return nothing so the assistant states
        # that the policy text does not answer this question.
        topical = [c for c in clauses if any(topic in c.text.lower() for topic in UNSUPPORTED_TOPICS)]
        if not topical:
            return []

    scored: list[dict] = []
    embeddings_ready = _ensure_embeddings(db, clauses)
    query_vector = None
    if embeddings_ready:
        vectors = sie_client.encode([query], is_query=True)
        query_vector = vectors[0] if vectors else None

    for clause in clauses:
        lexical = lexical_score(query_tokens, clause)
        semantic = 0.0
        if query_vector and clause.embedding:
            semantic = max(0.0, vector_similarity(query_vector, clause.embedding))
        combined = lexical + semantic * 3.0
        if combined <= 0:
            continue
        scored.append(
            {
                "clause": clause,
                "lexical": lexical,
                "semantic": semantic,
                "score": combined,
                "retrieval_method": "hybrid_sie" if semantic else "lexical",
            }
        )

    scored.sort(key=lambda entry: entry["score"], reverse=True)
    if not scored:
        return []
    best = scored[0]["score"]
    if best < 2.0:
        return []
    shortlist = scored[: max(top_k * 2, 4)]
    return [
        {
            "id": entry["clause"].id,
            "section": entry["clause"].section,
            "heading": entry["clause"].heading,
            "text": entry["clause"].text,
            "page": entry["clause"].page,
            "simple": entry["clause"].simple_explanation,
            "score": round(entry["score"], 3),
            "retrieval_method": entry["retrieval_method"],
        }
        for entry in shortlist
    ]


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
            ordered: list[dict] = []
            for entry in reranked:
                clause = by_id.get(entry["id"])
                if clause:
                    clause = {**clause, "rerank_score": round(entry["score"], 4)}
                    ordered.append(clause)
            if ordered:
                return ordered[:top_k], "sie_rerank"
    return candidates[:top_k], "score_order_fallback"


def build_citations(clauses: list[dict]) -> list[dict]:
    return [
        {
            "clause_id": clause["id"],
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
        # cross-encoder logits are unbounded; squash to 0..1
        return round(1 / (1 + math.exp(-float(base))), 2)
    return round(min(0.94, 0.55 + top.get("score", 0) / 12), 2)
