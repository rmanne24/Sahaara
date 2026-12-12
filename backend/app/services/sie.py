"""Superlinked SIE integration.

Uses the documented SIE HTTP surface:
  POST /v1/encode/{model}   generate embeddings
  POST /v1/score/{model}    rerank candidate items
  POST /v1/extract/{model}  zero-shot entity extraction
  POST /v1/audio/transcriptions  OpenAI-compatible speech-to-text

Authentication is a bearer key in SIE_API_KEY; the SDK reads the same variable
and defaults to api.superlinked.com. When no key is configured every call
returns None and the calling service uses its deterministic demo adapter, so the
product stays fully demonstrable and never fakes a live result.
"""
from __future__ import annotations

import json
import logging
import math
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("sahaara.sie")


def _first_embedding(payload: Any) -> list[float] | None:
    """Parse the documented encode response defensively."""
    if isinstance(payload, list):
        if payload and isinstance(payload[0], (int, float)):
            return [float(v) for v in payload]
        for entry in payload:
            found = _first_embedding(entry)
            if found:
                return found
        return None
    if isinstance(payload, dict):
        for key in ("dense", "embedding", "embeddings", "vector", "data", "results", "items"):
            if key in payload:
                found = _first_embedding(payload[key])
                if found:
                    return found
    return None


class SIEClient:
    def __init__(self) -> None:
        self.api_key = settings.SIE_API_KEY
        self.base_url = settings.SIE_BASE_URL.rstrip("/")
        self.embedding_model = settings.SIE_EMBEDDING_MODEL
        self.rerank_model = settings.SIE_RERANK_MODEL
        self.extract_model = settings.SIE_EXTRACT_MODEL
        self.last_error: str | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def status(self) -> dict:
        return {
            "configured": self.is_configured,
            "mode": "live" if self.is_configured else "demo",
            "base_url": self.base_url,
            "models": {
                "embedding": self.embedding_model,
                "rerank": self.rerank_model,
                "extract": self.extract_model,
            },
            "capabilities": {
                "embedding": self.is_configured,
                "rerank": self.is_configured,
                "entity_extraction": self.is_configured,
                "speech_to_text": self.is_configured,
            },
            "missing": [] if self.is_configured else ["SIE_API_KEY"],
            "last_error": self.last_error,
        }

    def _headers(self, accept_json: bool = True) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if accept_json:
            headers["Accept"] = "application/json"
        return headers

    def _post(self, path: str, json_body: dict) -> Any | None:
        if not self.is_configured:
            return None
        url = f"{self.base_url}{path}"
        try:
            response = httpx.post(
                url,
                json=json_body,
                headers=self._headers(),
                timeout=settings.SIE_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            self.last_error = None
            content_type = response.headers.get("content-type", "")
            if "application/json" in content_type:
                return response.json()
            return response.content
        except Exception as exc:  # noqa: BLE001 - integration must never break a workflow
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.warning("SIE call failed (%s): %s", path, self.last_error)
            return None

    def encode(self, texts: list[str], is_query: bool = False) -> list[list[float]] | None:
        if not self.is_configured or not texts:
            return None
        payload = self._post(
            f"/v1/encode/{self.embedding_model}",
            {
                "items": [{"text": text} for text in texts],
                "output_types": ["dense"],
                "is_query": is_query,
                "output_dtype": "float32",
            },
        )
        if payload is None:
            return None
        if isinstance(payload, bytes):
            return None
        results = payload.get("results") if isinstance(payload, dict) else payload
        if not isinstance(results, list):
            results = [payload]
        vectors: list[list[float]] = []
        for item in results:
            vector = _first_embedding(item)
            if vector is None:
                return None
            vectors.append(vector)
        if len(vectors) != len(texts):
            return None
        return vectors

    def score(self, query: str, items: list[dict]) -> list[dict] | None:
        if not self.is_configured or not items:
            return None
        payload = self._post(
            f"/v1/score/{self.rerank_model}",
            {
                "query": {"text": query},
                "items": [{"id": item["id"], "text": item["text"]} for item in items],
            },
        )
        if not payload or not isinstance(payload, dict):
            return None
        scores = payload.get("scores") or payload.get("results")
        if not isinstance(scores, list):
            return None
        parsed: list[dict] = []
        for idx, entry in enumerate(scores):
            if not isinstance(entry, dict):
                continue
            raw_score = entry.get("score")
            score: float | None = None
            if raw_score is not None and not isinstance(raw_score, bool):
                try:
                    val = float(raw_score)
                    if not (math.isnan(val) or math.isinf(val)):
                        score = val
                except (TypeError, ValueError):
                    score = None

            raw_rank = entry.get("rank")
            rank: float | None = None
            if raw_rank is not None and not isinstance(raw_rank, bool):
                try:
                    rval = float(raw_rank)
                    if not (math.isnan(rval) or math.isinf(rval)):
                        rank = rval
                except (TypeError, ValueError):
                    rank = None

            parsed.append(
                {
                    "id": entry.get("item_id") or entry.get("id"),
                    "score": score,
                    "rank": entry.get("rank"),
                    "_sort_key": (
                        (0, -score, idx)
                        if score is not None
                        else ((1, rank, idx) if rank is not None else (2, 0.0, idx))
                    ),
                }
            )
        if parsed:
            parsed.sort(key=lambda item: item["_sort_key"])
            for item in parsed:
                item.pop("_sort_key", None)
        return parsed or None

    def extract_entities(self, text: str, labels: list[str]) -> list[dict] | None:
        if not self.is_configured or not text:
            return None
        payload = self._post(
            f"/v1/extract/{self.extract_model}",
            {"items": [{"text": text}], "labels": labels},
        )
        if not payload:
            return None
        if isinstance(payload, dict):
            entities = payload.get("entities") or payload.get("results") or []
            return [e for e in entities if isinstance(e, dict)]
        return None

    def transcribe(self, filename: str, content: bytes, language: str) -> dict | None:
        if not self.is_configured:
            return None
        url = f"{self.base_url}/v1/audio/transcriptions"
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                files={"file": (filename, content)},
                data={"model": settings.STT_MODEL, "language": language},
                timeout=settings.SIE_TIMEOUT_SECONDS * 3,
            )
            response.raise_for_status()
            self.last_error = None
            return response.json()
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.warning("SIE transcription failed: %s", self.last_error)
            return None


sie_client = SIEClient()


def vector_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


def dumps(vector: list[float]) -> str:
    return json.dumps(vector)
