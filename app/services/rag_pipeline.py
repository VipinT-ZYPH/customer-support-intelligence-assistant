"""End-to-end RAG + MCP query orchestration pipeline."""

import re
import time
from typing import List, Optional, Tuple

from app.core.logging import get_logger
from app.models.query import QueryResponse, SourceReference
from app.services.llm import LLMProvider
from app.services.mcp import MCPService

logger = get_logger(__name__)

_CITATION_RE = re.compile(r"\[(S\d+)\]")
_RAW_PATH_CITATION_RE = re.compile(r"\[([a-z_]+/[a-z0-9_\-\.]+\.(?:txt|md|pdf))\]", re.IGNORECASE)


def _validate_citations(answer: str, valid_ids: set[str]) -> Tuple[List[str], List[str]]:
    """Validate bracketed citations in an LLM answer against selected MCP source IDs."""
    invalid_ids = sorted({cid for cid in _CITATION_RE.findall(answer) if cid not in valid_ids})
    raw_paths = sorted(set(_RAW_PATH_CITATION_RE.findall(answer)))
    return invalid_ids, raw_paths

INSUFFICIENT_CONTEXT_ANSWER = (
    "I could not find sufficient information in the customer support knowledge base "
    "to answer this question accurately. Please contact live customer support or submit "
    "a support ticket so an agent can assist you directly."
)


class RAGPipeline:
    """Coordinates MCP context construction and grounded LLM answer generation."""

    def __init__(self, mcp_service: MCPService, llm_provider: LLMProvider) -> None:
        self.mcp_service = mcp_service
        self.llm_provider = llm_provider

    def answer_query(
        self,
        query: str,
        top_k_per_category: Optional[int] = None,
        min_score: Optional[float] = None,
        include_mcp_context: bool = False,
    ) -> QueryResponse:
        """Process a customer query through MCP retrieval and grounded generation."""
        total_start = time.perf_counter()

        retrieval_start = time.perf_counter()
        mcp_context = self.mcp_service.build_context(
            query=query,
            top_k_per_category=top_k_per_category,
            min_score=min_score,
        )
        retrieval_latency_ms = round((time.perf_counter() - retrieval_start) * 1000, 2)

        warnings: List[str] = []
        if mcp_context.conflicts:
            for c in mcp_context.conflicts:
                warnings.append(
                    f"Source conflict on '{c.topic}': {c.summary} "
                    f"(Prioritize authoritative category '{c.authoritative_category}')."
                )

        if not mcp_context.has_sufficient_context:
            warnings.append(
                "Low retrieval confidence; abstained from generating an unsupported policy claim."
            )
            total_latency_ms = round((time.perf_counter() - total_start) * 1000, 2)
            return QueryResponse(
                query=query,
                answer=INSUFFICIENT_CONTEXT_ANSWER,
                grounded=True,
                insufficient_context=True,
                model_used=self.llm_provider.model_name,
                detected_intent=mcp_context.detected_intent,
                categories_used=mcp_context.categories_covered,
                sources=[],
                conflicts_detected=mcp_context.conflicts,
                warnings=warnings,
                mcp_context_preview=mcp_context.selected_chunks if include_mcp_context else None,
                retrieval_latency_ms=retrieval_latency_ms,
                generation_latency_ms=0.0,
                total_latency_ms=total_latency_ms,
            )

        gen_start = time.perf_counter()
        answer = self.llm_provider.generate(
            query=query,
            mcp_context=mcp_context.formatted_context,
        )
        generation_latency_ms = round((time.perf_counter() - gen_start) * 1000, 2)

        valid_ids = {item.reference_id for item in mcp_context.selected_chunks}
        invalid_ids, raw_paths = _validate_citations(answer, valid_ids)
        if invalid_ids:
            warnings.append(
                f"Citation validation flagged unknown source ID(s): {', '.join(invalid_ids)}."
            )
        if raw_paths:
            warnings.append(
                f"Citation validation flagged file-path citation(s) instead of [S#] IDs: {', '.join(raw_paths)}."
            )

        sources = [
            SourceReference(
                reference_id=item.reference_id,
                filename=item.filename,
                category=item.category,
                source_path=item.source_path,
                similarity_score=item.similarity_score,
                authority_weight=item.authority_weight,
                excerpt=(item.content[:240] + "...") if len(item.content) > 240 else item.content,
                is_synthetic=item.is_synthetic,
            )
            for item in mcp_context.selected_chunks
        ]

        total_latency_ms = round((time.perf_counter() - total_start) * 1000, 2)
        return QueryResponse(
            query=query,
            answer=answer,
            grounded=True,
            insufficient_context=False,
            model_used=self.llm_provider.model_name,
            detected_intent=mcp_context.detected_intent,
            categories_used=mcp_context.categories_covered,
            sources=sources,
            conflicts_detected=mcp_context.conflicts,
            warnings=warnings,
            mcp_context_preview=mcp_context.selected_chunks if include_mcp_context else None,
            retrieval_latency_ms=retrieval_latency_ms,
            generation_latency_ms=generation_latency_ms,
            total_latency_ms=total_latency_ms,
        )
