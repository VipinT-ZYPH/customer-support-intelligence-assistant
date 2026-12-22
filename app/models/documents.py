"""Pydantic schemas for documents and ingestion operations."""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentRecord(BaseModel):
    """Normalized representation of a loaded source document."""

    doc_id: str
    filename: str
    category: str
    source_path: str
    file_type: str
    content_hash: str
    text: str
    page_count: int = 1
    is_synthetic: bool = False
    ingested_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    extra_metadata: Dict[str, str] = Field(default_factory=dict)


class TextChunk(BaseModel):
    """A single chunk extracted from a document with preserved provenance metadata."""

    chunk_id: str
    doc_id: str
    filename: str
    category: str
    source_path: str
    chunk_index: int
    total_chunks: int
    content: str
    content_hash: str
    char_count: int
    page: Optional[int] = None
    is_synthetic: bool = False


class DocumentSummary(BaseModel):
    """Summary of an indexed document returned by GET /documents."""

    doc_id: str
    filename: str
    category: str
    source_path: str
    content_hash: str
    chunk_count: int
    is_synthetic: bool = False


class DocumentListResponse(BaseModel):
    """Response schema for GET /documents."""

    total_documents: int
    total_chunks: int
    categories: Dict[str, int]
    documents: List[DocumentSummary]


class IngestRequest(BaseModel):
    """Request schema for POST /ingest."""

    categories: Optional[List[str]] = Field(
        default=None,
        description="Optional subset of categories to ingest. Defaults to all categories.",
    )
    force_reindex: bool = Field(
        default=False,
        description="If true, re-embed and overwrite existing documents even if unchanged.",
    )


class IngestSkippedItem(BaseModel):
    """Details about a document that was skipped during ingestion."""

    source_path: str
    reason: str


class IngestResponse(BaseModel):
    """Response schema for POST /ingest."""

    status: str
    scanned_files: int
    ingested_documents: int
    updated_documents: int
    skipped_documents: int
    failed_documents: int
    chunks_created: int
    chunks_removed: int = 0
    categories_processed: Dict[str, int]
    errors: List[IngestSkippedItem] = Field(default_factory=list)
    skipped_details: List[IngestSkippedItem] = Field(default_factory=list)
    duration_ms: float
