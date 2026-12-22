"""Explicit Multi-Contextual Prompting (MCP) engine.

MCP is implemented as a dedicated orchestration component distinct from plain
single-pool top-k RAG retrieval. It:
1. Classifies query intent to adjust source authority weights.
2. Retrieves candidates separately across all knowledge-base categories.
3. Deduplicates overlapping or near-duplicate passages across sources.
4. Ranks retained chunks using a blend of semantic similarity and authority weight.
5. Detects factual contradictions across sources (durations, fees, support hours).
6. Surfaces explicit missing-context notes so the LLM never fabricates policies.
7. Assembles a clean, source-attributed, structured context block for generation.
"""

from difflib import SequenceMatcher
import re
from typing import Dict, List, Optional, Tuple

from app.core.config import DEFAULT_CATEGORY_AUTHORITY, SUPPORTED_CATEGORIES
from app.models.retrieval import ConflictFlag, MCPContext, MCPContextItem, RetrievedChunk
from app.services.retrieval import RetrievalService
from app.utils.text_cleaning import normalize_for_dedup


# Intent keyword patterns used to tailor category authority weights
_INTENT_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "warranty_claim": ("warranty", "repair", "broken", "stopped working", "defect", "covered", "claim", "rma", "months ago", "deductible", "extended"),
    "returns_policy": ("return", "refund", "restocking", "doa", "defective on arrival", "exchange", "shipping", "label", "hours", "phone", "call", "escalat"),
    "troubleshooting": ("error", "jam", "streak", "faded", "offline", "won't turn on", "no lights", "blinking", "reset", "clean", "e-04", "e-12", "e-99"),
    "setup_manual": ("install", "setup", "wifi", "wi-fi", "usb", "driver", "linux", "macos", "windows", "serial number", "firmware", "cardstock", "duty cycle"),
}

_INTENT_AUTHORITY_OVERRIDES: Dict[str, Dict[str, float]] = {
    "warranty_claim": {
        "warranty": 1.00,
        "support_policies": 0.94,
        "troubleshooting": 0.85,
        "manuals": 0.78,
        "faqs": 0.65,
    },
    "returns_policy": {
        "support_policies": 1.00,
        "warranty": 0.92,
        "faqs": 0.62,
        "manuals": 0.70,
        "troubleshooting": 0.65,
    },
    "troubleshooting": {
        "troubleshooting": 1.00,
        "manuals": 0.90,
        "warranty": 0.78,
        "support_policies": 0.70,
        "faqs": 0.68,
    },
    "setup_manual": {
        "manuals": 1.00,
        "troubleshooting": 0.84,
        "faqs": 0.76,
        "support_policies": 0.65,
        "warranty": 0.65,
    },
}

# Patterns for targeted policy conflict detection across sources
_RETURN_DAYS_RE = re.compile(
    r"(?:return\s+window|return\s+eligible\s+printers\s+within)\D{0,25}(\d+)\s*days?",
    re.IGNORECASE,
)
_REPLACEMENT_FEE_RE = re.compile(
    r"(?:express\s+replacement\s+fee\s+of\s+\$(\d+)|no\s+replacement\s+fee)",
    re.IGNORECASE,
)
_SUPPORT_HOURS_RE = re.compile(
    r"(24/7|monday\s+to\s+friday,\s*08:00\s+to\s+18:00)",
    re.IGNORECASE,
)
_WARRANTY_DURATION_RE = re.compile(
    r"(?:standard\s+warranty|limited\s+hardware\s+warranty|warranty\s+coverage)\D{0,40}(\d+)\s*months?",
    re.IGNORECASE,
)


def _token_jaccard(a: str, b: str) -> float:
    sa = set(a.split())
    sb = set(b.split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _is_near_duplicate(text_a: str, text_b: str, threshold: float) -> bool:
    norm_a = normalize_for_dedup(text_a)
    norm_b = normalize_for_dedup(text_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    if _token_jaccard(norm_a, norm_b) >= threshold:
        return True
    return SequenceMatcher(None, norm_a[:600], norm_b[:600]).ratio() >= threshold


def _extract_snippet(text: str, match: re.Match, radius: int = 80) -> str:
    start = max(0, match.start() - radius)
    end = min(len(text), match.end() + radius)
    snippet = text[start:end].replace("\n", " ").strip()
    return snippet


_CONFLICT_TOPIC_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "return_window": ("return window", "days to return", "return a printer", "change my mind", "return policy", "send back"),
    "replacement_fee": ("replacement fee", "express replacement", "fee for a warranty replacement", "fee for warranty replacement", "is there a fee"),
    "support_hours": ("phone support", "support hours", "when can i call", "live phone", "24/7"),
    "warranty_duration": ("how long is the warranty", "warranty duration", "warranty period", "months of warranty", "warranty expire"),
}


def detect_conflicts(
    items: List[MCPContextItem],
    authority_weights: Dict[str, float],
    query: str = "",
) -> List[ConflictFlag]:
    """Identify factual discrepancies across retrieved chunks relevant to the query."""
    conflicts: List[ConflictFlag] = []
    seen_pairs = set()
    q_lower = query.lower()

    def _topic_relevant(topic: str) -> bool:
        if not q_lower:
            return True
        keywords = _CONFLICT_TOPIC_KEYWORDS.get(topic, ())
        return any(kw in q_lower for kw in keywords)

    def _register(
        topic: str,
        summary: str,
        a: MCPContextItem,
        excerpt_a: str,
        b: MCPContextItem,
        excerpt_b: str,
    ) -> None:
        if not _topic_relevant(topic):
            return
        key = (topic, tuple(sorted([a.source_path, b.source_path])))
        if key in seen_pairs or a.source_path == b.source_path:
            return
        seen_pairs.add(key)
        auth_cat = (
            a.category
            if authority_weights.get(a.category, 0.0) >= authority_weights.get(b.category, 0.0)
            else b.category
        )
        conflicts.append(
            ConflictFlag(
                topic=topic,
                summary=summary,
                source_a=a.source_path,
                category_a=a.category,
                excerpt_a=excerpt_a,
                source_b=b.source_path,
                category_b=b.category,
                excerpt_b=excerpt_b,
                authoritative_category=auth_cat,
            )
        )

    # 1. Return window duration
    return_claims: List[Tuple[MCPContextItem, str, str]] = []
    for item in items:
        m = _RETURN_DAYS_RE.search(item.content)
        if m:
            return_claims.append((item, m.group(1), _extract_snippet(item.content, m)))
    for i in range(len(return_claims)):
        for j in range(i + 1, len(return_claims)):
            a, val_a, ex_a = return_claims[i]
            b, val_b, ex_b = return_claims[j]
            if val_a != val_b:
                _register(
                    topic="return_window",
                    summary=f"Conflicting return window: {val_a} days vs {val_b} days.",
                    a=a,
                    excerpt_a=ex_a,
                    b=b,
                    excerpt_b=ex_b,
                )

    # 2. Express replacement fee vs no replacement fee
    fee_claims: List[Tuple[MCPContextItem, str, str]] = []
    for item in items:
        m = _REPLACEMENT_FEE_RE.search(item.content)
        if m:
            val = f"${m.group(1)}" if m.group(1) else "no_fee"
            fee_claims.append((item, val, _extract_snippet(item.content, m)))
    for i in range(len(fee_claims)):
        for j in range(i + 1, len(fee_claims)):
            a, val_a, ex_a = fee_claims[i]
            b, val_b, ex_b = fee_claims[j]
            if val_a != val_b:
                _register(
                    topic="replacement_fee",
                    summary=f"Conflicting replacement fee statement: {val_a} vs {val_b}.",
                    a=a,
                    excerpt_a=ex_a,
                    b=b,
                    excerpt_b=ex_b,
                )

    # 3. Support hours
    hours_claims: List[Tuple[MCPContextItem, str, str]] = []
    for item in items:
        m = _SUPPORT_HOURS_RE.search(item.content)
        if m:
            val = "24/7" if "24/7" in m.group(1).lower() else "mon_fri_08_18"
            hours_claims.append((item, val, _extract_snippet(item.content, m)))
    for i in range(len(hours_claims)):
        for j in range(i + 1, len(hours_claims)):
            a, val_a, ex_a = hours_claims[i]
            b, val_b, ex_b = hours_claims[j]
            if val_a != val_b:
                _register(
                    topic="support_hours",
                    summary="Conflicting phone support hours between sources (24/7 vs Mon-Fri 08:00-18:00).",
                    a=a,
                    excerpt_a=ex_a,
                    b=b,
                    excerpt_b=ex_b,
                )

    # 4. Standard warranty duration
    wty_claims: List[Tuple[MCPContextItem, str, str]] = []
    for item in items:
        m = _WARRANTY_DURATION_RE.search(item.content)
        if m:
            wty_claims.append((item, m.group(1), _extract_snippet(item.content, m)))
    for i in range(len(wty_claims)):
        for j in range(i + 1, len(wty_claims)):
            a, val_a, ex_a = wty_claims[i]
            b, val_b, ex_b = wty_claims[j]
            if val_a != val_b:
                _register(
                    topic="warranty_duration",
                    summary=f"Conflicting warranty duration: {val_a} months vs {val_b} months.",
                    a=a,
                    excerpt_a=ex_a,
                    b=b,
                    excerpt_b=ex_b,
                )

    return conflicts


class MCPService:
    """Builds a structured, multi-category, conflict-aware context for the LLM."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        categories: Optional[List[str]] = None,
        per_category_k: int = 2,
        max_context_chunks: int = 8,
        dedup_threshold: float = 0.88,
        enable_conflict_detection: bool = True,
        default_min_score: float = 0.25,
    ) -> None:
        self.retrieval_service = retrieval_service
        self.categories = categories or list(SUPPORTED_CATEGORIES)
        self.per_category_k = per_category_k
        self.max_context_chunks = max_context_chunks
        self.dedup_threshold = dedup_threshold
        self.enable_conflict_detection = enable_conflict_detection
        self.default_min_score = default_min_score

    def classify_intent(self, query: str) -> str:
        """Rule-based query intent classifier used to weight source authority."""
        q = query.lower()
        scores: Dict[str, int] = {}
        for intent, keywords in _INTENT_KEYWORDS.items():
            scores[intent] = sum(1 for kw in keywords if kw in q)
        best_intent, best_score = max(scores.items(), key=lambda pair: pair[1])
        return best_intent if best_score > 0 else "general_support"

    def get_authority_weights(self, intent: str) -> Dict[str, float]:
        """Return category authority weights tuned to the detected intent."""
        return dict(_INTENT_AUTHORITY_OVERRIDES.get(intent, DEFAULT_CATEGORY_AUTHORITY))

    def build_context(
        self,
        query: str,
        top_k_per_category: Optional[int] = None,
        min_score: Optional[float] = None,
    ) -> MCPContext:
        """Execute multi-category retrieval, deduplication, ranking, and conflict analysis."""
        k_cat = top_k_per_category if top_k_per_category is not None else self.per_category_k
        threshold = min_score if min_score is not None else self.default_min_score

        intent = self.classify_intent(query)
        authority_weights = self.get_authority_weights(intent)

        raw_candidates: List[RetrievedChunk] = []
        for category in self.categories:
            cat_chunks = self.retrieval_service.retrieve_chunks(
                query=query,
                top_k=k_cat,
                category=category,
                min_score=threshold,
            )
            raw_candidates.extend(cat_chunks)

        # Score candidates by blending semantic similarity (75%) and authority weight (25%)
        scored_candidates: List[Tuple[float, float, RetrievedChunk]] = []
        for chunk in raw_candidates:
            auth = authority_weights.get(chunk.category, 0.70)
            combined = round(0.75 * chunk.similarity_score + 0.25 * auth, 4)
            scored_candidates.append((combined, auth, chunk))
        scored_candidates.sort(key=lambda item: item[0], reverse=True)

        # Deduplicate near-identical chunks while keeping the highest-ranked version
        kept: List[Tuple[float, float, RetrievedChunk]] = []
        dedup_removed = 0
        for combined, auth, chunk in scored_candidates:
            if any(
                _is_near_duplicate(chunk.content, existing_chunk.content, self.dedup_threshold)
                for _, _, existing_chunk in kept
            ):
                dedup_removed += 1
                continue
            kept.append((combined, auth, chunk))

        # Ensure diversity: first take top chunk from each covered category, then fill remaining slots
        selected: List[Tuple[float, float, RetrievedChunk]] = []
        used_ids = set()
        seen_cats = set()
        for entry in kept:
            _, _, chunk = entry
            if chunk.category not in seen_cats and len(selected) < self.max_context_chunks:
                selected.append(entry)
                used_ids.add(chunk.chunk_id)
                seen_cats.add(chunk.category)

        for entry in kept:
            _, _, chunk = entry
            if chunk.chunk_id in used_ids:
                continue
            if len(selected) >= self.max_context_chunks:
                break
            selected.append(entry)
            used_ids.add(chunk.chunk_id)

        selected.sort(key=lambda item: item[0], reverse=True)

        selected_items: List[MCPContextItem] = []
        for idx, (combined, auth, chunk) in enumerate(selected, start=1):
            selected_items.append(
                MCPContextItem(
                    reference_id=f"S{idx}",
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    filename=chunk.filename,
                    category=chunk.category,
                    source_path=chunk.source_path,
                    similarity_score=chunk.similarity_score,
                    authority_weight=auth,
                    combined_score=combined,
                    content=chunk.content,
                    is_synthetic=chunk.is_synthetic,
                )
            )

        categories_covered = sorted({item.category for item in selected_items})
        missing_categories = [cat for cat in self.categories if cat not in categories_covered]

        conflicts = (
            detect_conflicts(selected_items, authority_weights, query=query)
            if self.enable_conflict_detection and len(selected_items) >= 2
            else []
        )

        max_sim = max((i.similarity_score for i in selected_items), default=0.0)
        low_confidence = len(selected_items) == 0 or max_sim < threshold
        has_sufficient_context = len(selected_items) > 0 and not low_confidence

        coverage_notes: List[str] = []
        if not selected_items:
            coverage_notes.append(
                "No knowledge-base sources met the minimum similarity threshold."
            )
        else:
            coverage_notes.append(
                f"Retrieved context from {len(categories_covered)} of {len(self.categories)} categories: "
                + ", ".join(categories_covered)
                + "."
            )
        if missing_categories and selected_items:
            coverage_notes.append(
                "No relevant excerpts found in: " + ", ".join(missing_categories) + "."
            )
        if conflicts:
            coverage_notes.append(
                f"Detected {len(conflicts)} potential discrepancy/ies across sources; prefer higher-authority policy documents."
            )

        formatted_context = self._format_context(
            intent=intent,
            items=selected_items,
            conflicts=conflicts,
            coverage_notes=coverage_notes,
        )

        return MCPContext(
            query=query,
            detected_intent=intent,
            categories_queried=list(self.categories),
            categories_covered=categories_covered,
            missing_categories=missing_categories,
            raw_candidates_count=len(raw_candidates),
            deduplicated_removed_count=dedup_removed,
            selected_chunks=selected_items,
            conflicts=conflicts,
            low_confidence=low_confidence,
            has_sufficient_context=has_sufficient_context,
            coverage_notes=coverage_notes,
            formatted_context=formatted_context,
            authority_weights_used=authority_weights,
        )

    def _format_context(
        self,
        intent: str,
        items: List[MCPContextItem],
        conflicts: List[ConflictFlag],
        coverage_notes: List[str],
    ) -> str:
        """Format multi-category evidence into a structured prompt context."""
        if not items:
            return "NO RELEVANT SOURCES RETRIEVED."

        lines: List[str] = [
            f"Detected Query Intent: {intent}",
            "Coverage Summary:",
        ]
        for note in coverage_notes:
            lines.append(f"- {note}")

        if conflicts:
            lines.append("")
            lines.append("SOURCE CONFLICTS DETECTED (Prioritize Official Policy / Higher Authority):")
            for c in conflicts:
                lines.append(
                    f"- [{c.topic}] {c.summary} "
                    f"({c.source_a} [{c.category_a}] vs {c.source_b} [{c.category_b}]; "
                    f"authoritative category: {c.authoritative_category})"
                )

        lines.append("")
        lines.append("RETRIEVED MULTI-CATEGORY EVIDENCE:")
        for item in items:
            lines.append(
                f"\n[{item.reference_id}] Source: {item.source_path} "
                f"| Category: {item.category} "
                f"| Similarity: {item.similarity_score:.2f} "
                f"| Authority: {item.authority_weight:.2f}"
            )
            lines.append(item.content)

        return "\n".join(lines).strip()
