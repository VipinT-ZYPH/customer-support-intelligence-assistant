"""Semantic retrieval service with optional lightweight hybrid keyword boosting."""

import re
import time
from typing import Dict, List, Optional, Tuple

from app.models.retrieval import RetrievalResponse, RetrievedChunk
from app.services.vector_store import VectorStoreService

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "your", "you", "about",
    "into", "what", "when", "where", "how", "does", "should", "under", "within",
    "my", "it", "is", "in", "on", "to", "of", "a", "an", "or", "if", "at",
}

# Lightweight domain synonym expansion for colloquial customer-support phrasing
_QUERY_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "dead": ("doa", "defective", "non-functional", "arrival"),
    "box": ("doa", "delivery", "arrival", "defective"),
    "arrived": ("doa", "delivery", "arrival"),
    "broken": ("defect", "non-functional", "repair", "fault"),
    "call": ("phone", "hours", "support"),
    "shop": ("commercial", "high-volume", "duty"),
    "spill": ("liquid", "accidental", "damage"),
    "spilled": ("liquid", "accidental", "damage"),
    "coffee": ("liquid", "spill", "accidental"),
}


def _keywords(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9\-]*", text.lower())
    return {t for t in tokens if len(t) > 1 and t not in _STOPWORDS}


def _keyword_overlap_score(query: str, content: str) -> float:
    """Compute a normalized [0, 1] lexical + domain-synonym boost score."""
    q_terms = _keywords(query)
    if not q_terms:
        return 0.0
    expanded = set(q_terms)
    for term in q_terms:
        for syn in _QUERY_SYNONYMS.get(term, ()):
            expanded.add(syn)

    c_terms = _keywords(content)
    if not c_terms:
        return 0.0

    direct_hits = len(q_terms & c_terms)
    syn_hits = len((expanded - q_terms) & c_terms)
    # Synonym matches count at 0.7 weight relative to direct query terms
    raw = (direct_hits + 0.7 * syn_hits) / len(q_terms)
    return min(1.0, round(raw, 4))


class RetrievalService:
    """Handles query embedding, top-k retrieval, optional hybrid boost, and confidence checks."""

    def __init__(
        self,
        vector_store: VectorStoreService,
        default_top_k: int = 5,
        default_min_score: float = 0.30,
        hybrid_boost_weight: float = 0.15,
    ) -> None:
        self.vector_store = vector_store
        self.default_top_k = default_top_k
        self.default_min_score = default_min_score
        self.hybrid_boost_weight = max(0.0, min(0.5, hybrid_boost_weight))

    def retrieve_chunks(
        self,
        query: str,
        top_k: Optional[int] = None,
        category: Optional[str] = None,
        min_score: Optional[float] = None,
    ) -> List[RetrievedChunk]:
        """Return matching chunks above `min_score` sorted by descending hybrid/dense score.

        When `hybrid_boost_weight == 0.0`, pure dense cosine retrieval is used unchanged.
        When `hybrid_boost_weight > 0.0`, a wider candidate pool is fetched and re-ranked
        using `(1 - w) * dense_sim + w * keyword_boost`, while filtering uses the boosted score.
        """
        k = top_k if top_k is not None else self.default_top_k
        threshold = min_score if min_score is not None else self.default_min_score

        fetch_k = max(k * 2, 10) if self.hybrid_boost_weight > 0.0 else k
        candidates = self.vector_store.search(query=query, top_k=fetch_k, category=category)

        scored: List[RetrievedChunk] = []
        w = self.hybrid_boost_weight
        for chunk in candidates:
            if w > 0.0:
                kw_score = _keyword_overlap_score(query, chunk.content)
                hybrid_score = round(min(1.0, (1.0 - w) * chunk.similarity_score + w * kw_score), 4)
                chunk = chunk.model_copy(update={"similarity_score": hybrid_score})
            if chunk.similarity_score >= threshold:
                scored.append(chunk)

        scored.sort(key=lambda c: c.similarity_score, reverse=True)
        return scored[:k]

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        category: Optional[str] = None,
        min_score: Optional[float] = None,
    ) -> RetrievalResponse:
        """Execute retrieval and wrap results with timing & confidence metadata."""
        start = time.perf_counter()
        k = top_k if top_k is not None else self.default_top_k
        threshold = min_score if min_score is not None else self.default_min_score

        results = self.retrieve_chunks(
            query=query,
            top_k=k,
            category=category,
            min_score=threshold,
        )
        low_confidence = len(results) == 0 or max(r.similarity_score for r in results) < threshold
        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        return RetrievalResponse(
            query=query,
            top_k=k,
            min_score=threshold,
            low_confidence=low_confidence,
            result_count=len(results),
            results=results,
            latency_ms=latency_ms,
        )
