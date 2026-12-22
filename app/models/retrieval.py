"""Pydantic schemas for retrieval and Multi-Contextual Prompting (MCP)."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """A single chunk returned by semantic retrieval."""

    chunk_id: str
    doc_id: str
    filename: str
    category: str
    source_path: str
    chunk_index: int
    content: str
    similarity_score: float = Field(ge=0.0, le=1.0)
    page: Optional[int] = None
    is_synthetic: bool = False


class RetrievalRequest(BaseModel):
    """Request schema for POST /retrieval."""

    query: str = Field(..., min_length=2, max_length=2000)
    top_k: Optional[int] = Field(default=None, ge=1, le=25)
    category: Optional[str] = Field(
        default=None,
        description="Optional category filter.",
    )
    min_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class RetrievalResponse(BaseModel):
    """Response schema for POST /retrieval."""

    query: str
    top_k: int
    min_score: float
    low_confidence: bool
    result_count: int
    results: List[RetrievedChunk]
    latency_ms: float


class ConflictFlag(BaseModel):
    """Represents a detected discrepancy between two retrieved sources."""

    topic: str
    summary: str
    source_a: str
    category_a: str
    excerpt_a: str
    source_b: str
    category_b: str
    excerpt_b: str
    authoritative_category: str


class MCPContextItem(BaseModel):
    """A deduplicated, authority-ranked chunk included in MCP context."""

    reference_id: str
    chunk_id: str
    doc_id: str
    filename: str
    category: str
    source_path: str
    similarity_score: float
    authority_weight: float
    combined_score: float
    content: str
    is_synthetic: bool = False


class MCPContext(BaseModel):
    """Structured output produced by the Multi-Contextual Prompting engine."""

    query: str
    detected_intent: str
    categories_queried: List[str]
    categories_covered: List[str]
    missing_categories: List[str]
    raw_candidates_count: int
    deduplicated_removed_count: int
    selected_chunks: List[MCPContextItem]
    conflicts: List[ConflictFlag] = Field(default_factory=list)
    low_confidence: bool = False
    has_sufficient_context: bool = True
    coverage_notes: List[str] = Field(default_factory=list)
    formatted_context: str = ""
    authority_weights_used: Dict[str, float] = Field(default_factory=dict)
