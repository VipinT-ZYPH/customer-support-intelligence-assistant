"""Shared pytest fixtures and lightweight fakes for fast isolated testing."""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
import hashlib
import math

import pytest

from app.core.config import Settings
from app.models.documents import DocumentListResponse, DocumentSummary, TextChunk
from app.models.retrieval import RetrievedChunk
from app.services.llm import LLMProvider


class FakeEmbeddingService:
    """Deterministic bag-of-words hashed embedding service for fast unit tests."""

    def __init__(self, dim: int = 128) -> None:
        self.dim = dim
        self.model_name = "fake-hash-embedder"
        self.is_loaded = True

    def _encode_one(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        for tok in text.lower().split():
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [self._encode_one(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._encode_one(query)


def _cosine_sim(a: List[float], b: List[float]) -> float:
    return round(max(0.0, min(1.0, sum(x * y for x, y in zip(a, b)))), 4)


class InMemoryVectorStore:
    """Lightweight in-memory VectorStoreService test double."""

    def __init__(self, embedding_service: Optional[FakeEmbeddingService] = None) -> None:
        self.embedding_service = embedding_service or FakeEmbeddingService()
        self._items: Dict[str, dict] = {}

    def count(self) -> int:
        return len(self._items)

    def upsert_document_chunks(self, doc_content_hash: str, chunks: List[TextChunk]) -> int:
        if not chunks:
            return 0
        vectors = self.embedding_service.embed_texts([c.content for c in chunks])
        for chunk, vec in zip(chunks, vectors):
            self._items[chunk.chunk_id] = {
                "chunk": chunk,
                "doc_content_hash": doc_content_hash,
                "vector": vec,
            }
        return len(chunks)

    def upsert_chunks(self, chunks: List[TextChunk]) -> int:
        return self.upsert_document_chunks("chunk-hash", chunks)

    def delete_document(self, doc_id: str) -> int:
        to_delete = [cid for cid, entry in self._items.items() if entry["chunk"].doc_id == doc_id]
        for cid in to_delete:
            del self._items[cid]
        return len(to_delete)

    def get_document_hashes(self) -> Dict[str, str]:
        hashes: Dict[str, str] = {}
        for entry in self._items.values():
            hashes[entry["chunk"].doc_id] = entry["doc_content_hash"]
        return hashes

    def list_documents(self) -> DocumentListResponse:
        grouped: Dict[str, DocumentSummary] = {}
        cat_counts: Dict[str, int] = {}
        for entry in self._items.values():
            c: TextChunk = entry["chunk"]
            if c.doc_id not in grouped:
                grouped[c.doc_id] = DocumentSummary(
                    doc_id=c.doc_id,
                    filename=c.filename,
                    category=c.category,
                    source_path=c.source_path,
                    content_hash=entry["doc_content_hash"],
                    chunk_count=1,
                    is_synthetic=c.is_synthetic,
                )
                cat_counts[c.category] = cat_counts.get(c.category, 0) + 1
            else:
                grouped[c.doc_id].chunk_count += 1
        return DocumentListResponse(
            total_documents=len(grouped),
            total_chunks=len(self._items),
            categories=cat_counts,
            documents=list(grouped.values()),
        )

    def search(self, query: str, top_k: int = 5, category: Optional[str] = None) -> List[RetrievedChunk]:
        if not self._items:
            return []
        qvec = self.embedding_service.embed_query(query)
        scored: List[RetrievedChunk] = []
        for entry in self._items.values():
            c: TextChunk = entry["chunk"]
            if category and c.category != category:
                continue
            sim = _cosine_sim(qvec, entry["vector"])
            scored.append(
                RetrievedChunk(
                    chunk_id=c.chunk_id,
                    doc_id=c.doc_id,
                    filename=c.filename,
                    category=c.category,
                    source_path=c.source_path,
                    chunk_index=c.chunk_index,
                    content=c.content,
                    similarity_score=sim,
                    page=c.page,
                    is_synthetic=c.is_synthetic,
                )
            )
        scored.sort(key=lambda r: r.similarity_score, reverse=True)
        return scored[:top_k]


class FakeLLMProvider(LLMProvider):
    """Deterministic LLM stub for fast unit/integration tests."""

    def __init__(self, response: str = "Grounded test answer [S1].", available: bool = True) -> None:
        self._response = response
        self._available = available
        self.last_context: Optional[str] = None

    @property
    def model_name(self) -> str:
        return "fake-mistral"

    def is_available(self) -> Tuple[bool, str]:
        return (self._available, "Fake LLM ready." if self._available else "Fake LLM offline.")

    def generate(self, query: str, mcp_context: str) -> str:
        self.last_context = mcp_context
        return self._response


@pytest.fixture
def sample_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=Path("data"),
        chroma_db_dir=tmp_path / "chroma_test",
        eval_dataset_path=Path("evaluation/dataset.json"),
        eval_results_dir=tmp_path / "eval_results",
    )
