"""Persistent ChromaDB vector store service."""

from pathlib import Path
from typing import Dict, List, Optional

from app.core.exceptions import VectorStoreError
from app.core.logging import get_logger
from app.models.documents import DocumentListResponse, DocumentSummary, TextChunk
from app.models.retrieval import RetrievedChunk
from app.services.embeddings import EmbeddingService

logger = get_logger(__name__)


def _cosine_distance_to_similarity(distance: float) -> float:
    """Convert Chroma cosine distance (0 = identical, 2 = opposite) into [0, 1] similarity."""
    similarity = 1.0 - float(distance)
    return round(max(0.0, min(1.0, similarity)), 4)


class VectorStoreService:
    """Manages persistent ChromaDB storage, indexing, metadata lookup, and search."""

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str,
        embedding_service: EmbeddingService,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.collection_name = collection_name
        self.embedding_service = embedding_service
        self._client = None
        self._collection = None

    def _ensure_collection(self):
        if self._collection is not None:
            return self._collection
        try:
            import chromadb

            self.persist_dir.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                "Connected to ChromaDB at '%s' (collection='%s', count=%d)",
                self.persist_dir,
                self.collection_name,
                self._collection.count(),
            )
            return self._collection
        except Exception as exc:
            raise VectorStoreError(f"Failed to initialize ChromaDB: {exc}") from exc

    def count(self) -> int:
        """Return total number of stored chunks."""
        collection = self._ensure_collection()
        return int(collection.count())

    def upsert_chunks(self, chunks: List[TextChunk]) -> int:
        """Embed and upsert a list of TextChunk records into ChromaDB."""
        if not chunks:
            return 0
        collection = self._ensure_collection()
        texts = [c.content for c in chunks]
        embeddings = self.embedding_service.embed_texts(texts)

        ids = [c.chunk_id for c in chunks]
        metadatas = [
            {
                "doc_id": c.doc_id,
                "filename": c.filename,
                "category": c.category,
                "source_path": c.source_path,
                "chunk_index": c.chunk_index,
                "total_chunks": c.total_chunks,
                "doc_content_hash": c.content_hash,
                "char_count": c.char_count,
                "page": c.page if c.page is not None else -1,
                "is_synthetic": c.is_synthetic,
            }
            for c in chunks
        ]
        # Store the file-level hash separately on doc metadata if attached externally;
        # upsert_document_chunks below handles file hash cleanly.
        try:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )
            return len(chunks)
        except Exception as exc:
            raise VectorStoreError(f"Failed to upsert chunks: {exc}") from exc

    def upsert_document_chunks(self, doc_content_hash: str, chunks: List[TextChunk]) -> int:
        """Embed and upsert chunks carrying the parent document's SHA-256 hash."""
        if not chunks:
            return 0
        collection = self._ensure_collection()
        texts = [c.content for c in chunks]
        embeddings = self.embedding_service.embed_texts(texts)

        ids = [c.chunk_id for c in chunks]
        metadatas = [
            {
                "doc_id": c.doc_id,
                "filename": c.filename,
                "category": c.category,
                "source_path": c.source_path,
                "chunk_index": c.chunk_index,
                "total_chunks": c.total_chunks,
                "doc_content_hash": doc_content_hash,
                "char_count": c.char_count,
                "page": c.page if c.page is not None else -1,
                "is_synthetic": c.is_synthetic,
            }
            for c in chunks
        ]
        try:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )
            return len(chunks)
        except Exception as exc:
            raise VectorStoreError(f"Failed to upsert document chunks: {exc}") from exc

    def delete_document(self, doc_id: str) -> int:
        """Delete all stored chunks belonging to `doc_id`."""
        collection = self._ensure_collection()
        existing = collection.get(where={"doc_id": doc_id}, include=[])
        ids = existing.get("ids") or []
        if not ids:
            return 0
        collection.delete(ids=ids)
        return len(ids)

    def get_document_hashes(self) -> Dict[str, str]:
        """Return `{doc_id: doc_content_hash}` for all indexed documents."""
        collection = self._ensure_collection()
        data = collection.get(include=["metadatas"])
        hashes: Dict[str, str] = {}
        for meta in data.get("metadatas") or []:
            if not meta:
                continue
            doc_id = meta.get("doc_id")
            doc_hash = meta.get("doc_content_hash")
            if doc_id and doc_hash:
                hashes[doc_id] = str(doc_hash)
        return hashes

    def list_documents(self) -> DocumentListResponse:
        """Aggregate metadata for all indexed documents."""
        collection = self._ensure_collection()
        data = collection.get(include=["metadatas"])
        grouped: Dict[str, DocumentSummary] = {}
        cat_counts: Dict[str, int] = {}

        metadatas = data.get("metadatas") or []
        for meta in metadatas:
            if not meta:
                continue
            doc_id = str(meta.get("doc_id", ""))
            if not doc_id:
                continue
            if doc_id not in grouped:
                category = str(meta.get("category", "unknown"))
                grouped[doc_id] = DocumentSummary(
                    doc_id=doc_id,
                    filename=str(meta.get("filename", "")),
                    category=category,
                    source_path=str(meta.get("source_path", "")),
                    content_hash=str(meta.get("doc_content_hash", "")),
                    chunk_count=1,
                    is_synthetic=bool(meta.get("is_synthetic", False)),
                )
                cat_counts[category] = cat_counts.get(category, 0) + 1
            else:
                grouped[doc_id].chunk_count += 1

        docs = sorted(grouped.values(), key=lambda d: (d.category, d.filename))
        return DocumentListResponse(
            total_documents=len(docs),
            total_chunks=len(metadatas),
            categories=cat_counts,
            documents=docs,
        )

    def search(
        self,
        query: str,
        top_k: int = 5,
        category: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """Semantic vector search over indexed chunks."""
        collection = self._ensure_collection()
        total = collection.count()
        if total == 0:
            return []

        query_embedding = self.embedding_service.embed_query(query)
        where_filter = {"category": category} if category else None
        n_results = min(top_k, total)

        try:
            raw = collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            raise VectorStoreError(f"Vector search failed: {exc}") from exc

        ids = (raw.get("ids") or [[]])[0]
        documents = (raw.get("documents") or [[]])[0]
        metadatas = (raw.get("metadatas") or [[]])[0]
        distances = (raw.get("distances") or [[]])[0]

        results: List[RetrievedChunk] = []
        for chunk_id, doc_text, meta, dist in zip(ids, documents, metadatas, distances):
            if not meta:
                continue
            page_val = meta.get("page")
            results.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    doc_id=str(meta.get("doc_id", "")),
                    filename=str(meta.get("filename", "")),
                    category=str(meta.get("category", "")),
                    source_path=str(meta.get("source_path", "")),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    content=str(doc_text or ""),
                    similarity_score=_cosine_distance_to_similarity(dist),
                    page=int(page_val) if isinstance(page_val, int) and page_val > 0 else None,
                    is_synthetic=bool(meta.get("is_synthetic", False)),
                )
            )
        return results
