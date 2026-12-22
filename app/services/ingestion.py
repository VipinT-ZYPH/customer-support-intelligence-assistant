"""Document loading, validation, deduplication, and incremental ingestion service."""

from pathlib import Path
import time
from typing import Dict, List, Optional, Tuple

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import SUPPORTED_CATEGORIES
from app.core.logging import get_logger
from app.models.documents import DocumentRecord, IngestResponse, IngestSkippedItem
from app.services.chunking import ChunkingService
from app.services.vector_store import VectorStoreService
from app.utils.hashing import sha256_file, sha256_text
from app.utils.text_cleaning import clean_text

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}
SYNTHETIC_MARKER = "[SYNTHETIC SAMPLE DATA"


def _make_doc_id(category: str, filename: str) -> str:
    """Create a stable deterministic document ID from category and filename."""
    return f"{category}__{sha256_text(f'{category}/{filename}')[:12]}"


def _load_text_file(path: Path) -> Tuple[str, int]:
    """Read a UTF-8 (with fallback latin-1) text file."""
    raw = path.read_bytes()
    if not raw:
        return "", 0
    try:
        return raw.decode("utf-8"), 1
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace"), 1


def _load_pdf_file(path: Path) -> Tuple[str, int]:
    """Extract text across all pages of a PDF file."""
    reader = PdfReader(str(path))
    pages_text: List[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages_text.append(extracted)
    return "\n\n".join(pages_text), len(reader.pages)


class IngestionService:
    """Scans category directories, avoids duplicate ingestion, and indexes chunks."""

    def __init__(
        self,
        data_dir: Path,
        chunking_service: ChunkingService,
        vector_store: VectorStoreService,
        valid_categories: Optional[List[str]] = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.chunking_service = chunking_service
        self.vector_store = vector_store
        self.valid_categories = valid_categories or list(SUPPORTED_CATEGORIES)

    def load_file(self, path: Path, category: str) -> Tuple[Optional[DocumentRecord], Optional[str]]:
        """Load and validate a single document file.

        Returns `(DocumentRecord, None)` on success or `(None, reason)` if skipped/invalid.
        """
        if not path.is_file():
            return None, "Not a regular file"

        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            return None, f"Unsupported file extension: {ext}"

        try:
            if ext == ".pdf":
                text, page_count = _load_pdf_file(path)
            else:
                text, page_count = _load_text_file(path)
        except (PdfReadError, OSError, ValueError) as exc:
            logger.error("Failed to read %s: %s", path, exc)
            return None, f"Unreadable or corrupted file: {exc}"

        cleaned = clean_text(text)
        if not cleaned:
            return None, "Empty document or no extractable text"

        content_hash = sha256_file(path)
        source_path = f"{category}/{path.name}"
        is_synthetic = SYNTHETIC_MARKER in text[:300]

        record = DocumentRecord(
            doc_id=_make_doc_id(category, path.name),
            filename=path.name,
            category=category,
            source_path=source_path,
            file_type=ext.lstrip("."),
            content_hash=content_hash,
            text=cleaned,
            page_count=max(page_count, 1),
            is_synthetic=is_synthetic,
        )
        return record, None

    def ingest_all(
        self,
        categories: Optional[List[str]] = None,
        force_reindex: bool = False,
    ) -> IngestResponse:
        """Ingest documents from category folders into persistent vector storage."""
        start_time = time.perf_counter()
        target_categories = [
            c for c in (categories or self.valid_categories) if c in self.valid_categories
        ]

        existing_hashes: Dict[str, str] = self.vector_store.get_document_hashes()
        seen_content_hashes = set()

        scanned_files = 0
        ingested_documents = 0
        updated_documents = 0
        skipped_documents = 0
        failed_documents = 0
        chunks_created = 0
        chunks_removed = 0
        categories_processed: Dict[str, int] = {cat: 0 for cat in target_categories}
        errors: List[IngestSkippedItem] = []
        skipped_details: List[IngestSkippedItem] = []

        for category in target_categories:
            cat_dir = self.data_dir / category
            if not cat_dir.exists():
                logger.warning("Category directory does not exist: %s", cat_dir)
                continue

            for file_path in sorted(cat_dir.iterdir()):
                if file_path.is_dir():
                    continue
                if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue

                scanned_files += 1
                source_label = f"{category}/{file_path.name}"
                record, err_reason = self.load_file(file_path, category)

                if err_reason or record is None:
                    if err_reason and "Empty" in err_reason:
                        skipped_documents += 1
                        skipped_details.append(
                            IngestSkippedItem(source_path=source_label, reason=err_reason)
                        )
                    else:
                        failed_documents += 1
                        errors.append(
                            IngestSkippedItem(
                                source_path=source_label,
                                reason=err_reason or "Unknown load error",
                            )
                        )
                    continue

                # Duplicate content check within the same ingestion run
                if not force_reindex and record.content_hash in seen_content_hashes:
                    skipped_documents += 1
                    skipped_details.append(
                        IngestSkippedItem(
                            source_path=source_label,
                            reason="Duplicate content detected in current ingestion batch",
                        )
                    )
                    continue
                seen_content_hashes.add(record.content_hash)

                # Incremental check against persisted index
                prev_hash = existing_hashes.get(record.doc_id)
                if not force_reindex and prev_hash == record.content_hash:
                    skipped_documents += 1
                    skipped_details.append(
                        IngestSkippedItem(
                            source_path=source_label,
                            reason="Unchanged (already indexed with matching SHA-256 hash)",
                        )
                    )
                    continue

                chunks = self.chunking_service.chunk_document(record)
                if not chunks:
                    skipped_documents += 1
                    skipped_details.append(
                        IngestSkippedItem(
                            source_path=source_label,
                            reason="No chunks generated after text cleaning",
                        )
                    )
                    continue

                if prev_hash is not None:
                    removed = self.vector_store.delete_document(record.doc_id)
                    chunks_removed += removed
                    updated_documents += 1
                else:
                    ingested_documents += 1

                self.vector_store.upsert_document_chunks(record.content_hash, chunks)
                chunks_created += len(chunks)
                categories_processed[category] = categories_processed.get(category, 0) + 1
                logger.info(
                    "Indexed %s (%d chunks, synthetic=%s)",
                    source_label,
                    len(chunks),
                    record.is_synthetic,
                )

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        status = "completed" if failed_documents == 0 else "completed_with_errors"

        return IngestResponse(
            status=status,
            scanned_files=scanned_files,
            ingested_documents=ingested_documents,
            updated_documents=updated_documents,
            skipped_documents=skipped_documents,
            failed_documents=failed_documents,
            chunks_created=chunks_created,
            chunks_removed=chunks_removed,
            categories_processed=categories_processed,
            errors=errors,
            skipped_details=skipped_details,
            duration_ms=duration_ms,
        )
