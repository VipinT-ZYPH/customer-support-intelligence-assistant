"""Pydantic schemas for end-to-end query answering."""

from typing import List, Optional

from pydantic import BaseModel, Field

from app.models.retrieval import ConflictFlag, MCPContextItem


class SourceReference(BaseModel):
    """Public source citation included with an assistant answer."""

    reference_id: str
    filename: str
    category: str
    source_path: str
    similarity_score: float
    authority_weight: float
    excerpt: str
    is_synthetic: bool = False


class QueryRequest(BaseModel):
    """Request schema for POST /query."""

    query: str = Field(..., min_length=2, max_length=2000)
    top_k_per_category: Optional[int] = Field(default=None, ge=1, le=5)
    min_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    include_mcp_context: bool = Field(
        default=False,
        description="If true, include the assembled MCP context metadata (never system prompts).",
    )


class QueryResponse(BaseModel):
    """Response schema for POST /query."""

    query: str
    answer: str
    grounded: bool
    insufficient_context: bool
    model_used: str
    detected_intent: str
    categories_used: List[str]
    sources: List[SourceReference]
    conflicts_detected: List[ConflictFlag] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    mcp_context_preview: Optional[List[MCPContextItem]] = None
    retrieval_latency_ms: float
    generation_latency_ms: float
    total_latency_ms: float
