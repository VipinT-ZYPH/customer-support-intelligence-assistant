"""Text preprocessing and configurable document chunking service."""

from typing import List

from app.core.logging import get_logger
from app.models.documents import DocumentRecord, TextChunk
from app.utils.hashing import sha256_text
from app.utils.text_cleaning import clean_text

logger = get_logger(__name__)


def _recursive_split(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    """Split text into overlapping chunks preferring paragraph and sentence boundaries."""
    if len(text) <= chunk_size:
        return [text]

    # Prefer LangChain's RecursiveCharacterTextSplitter when available
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
        )
        return [s.strip() for s in splitter.split_text(text) if s.strip()]
    except ImportError:
        pass

    # Deterministic built-in fallback with identical boundary semantics
    chunks: List[str] = []
    start = 0
    length = len(text)
    separators = ("\n\n", "\n", ". ", " ")

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            window = text[start:end]
            split_pos = -1
            for sep in separators:
                pos = window.rfind(sep)
                if pos > chunk_size // 3:
                    split_pos = pos + len(sep)
                    break
            if split_pos != -1:
                end = start + split_pos

        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break

        next_start = end - chunk_overlap
        start = next_start if next_start > start else end

    return chunks


class ChunkingService:
    """Cleans documents and splits them into metadata-rich overlapping chunks."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and strictly less than chunk_size")
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_document(self, doc: DocumentRecord) -> List[TextChunk]:
        """Clean and split a single DocumentRecord into TextChunk objects."""
        cleaned = clean_text(doc.text)
        if not cleaned:
            logger.warning("Document %s produced empty text after cleaning.", doc.source_path)
            return []

        raw_chunks = _recursive_split(cleaned, self.chunk_size, self.chunk_overlap)
        total = len(raw_chunks)
        chunks: List[TextChunk] = []

        for idx, content in enumerate(raw_chunks):
            chunk_id = f"{doc.doc_id}::chunk_{idx:04d}"
            chunks.append(
                TextChunk(
                    chunk_id=chunk_id,
                    doc_id=doc.doc_id,
                    filename=doc.filename,
                    category=doc.category,
                    source_path=doc.source_path,
                    chunk_index=idx,
                    total_chunks=total,
                    content=content,
                    content_hash=sha256_text(content),
                    char_count=len(content),
                    page=1 if doc.page_count == 1 else None,
                    is_synthetic=doc.is_synthetic,
                )
            )
        return chunks

    def chunk_documents(self, documents: List[DocumentRecord]) -> List[TextChunk]:
        """Chunk a batch of documents."""
        all_chunks: List[TextChunk] = []
        for doc in documents:
            all_chunks.extend(self.chunk_document(doc))
        return all_chunks
