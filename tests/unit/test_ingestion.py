"""Unit tests for document ingestion, deduplication, and error handling."""

from pathlib import Path

from app.services.chunking import ChunkingService
from app.services.ingestion import IngestionService
from tests.conftest import InMemoryVectorStore


def test_ingestion_handles_duplicates_empty_and_incremental_updates(tmp_path: Path):
    wty_dir = tmp_path / "warranty"
    faq_dir = tmp_path / "faqs"
    wty_dir.mkdir(parents=True)
    faq_dir.mkdir(parents=True)

    (wty_dir / "policy.txt").write_text(
        "[SYNTHETIC SAMPLE DATA] Warranty lasts 12 months for defects.", encoding="utf-8"
    )
    (wty_dir / "policy_copy.txt").write_text(
        "[SYNTHETIC SAMPLE DATA] Warranty lasts 12 months for defects.", encoding="utf-8"
    )
    (faq_dir / "empty.txt").write_text("   \n\t  ", encoding="utf-8")
    (faq_dir / "corrupt.pdf").write_bytes(b"not a real pdf binary")

    store = InMemoryVectorStore()
    service = IngestionService(
        data_dir=tmp_path,
        chunking_service=ChunkingService(chunk_size=1000, chunk_overlap=200),
        vector_store=store,
        valid_categories=["warranty", "faqs"],
    )

    first = service.ingest_all()
    assert first.scanned_files == 4
    assert first.ingested_documents == 1
    assert first.skipped_documents == 2  # 1 duplicate + 1 empty
    assert first.failed_documents == 1   # 1 corrupt PDF
    assert first.status == "completed_with_errors"

    # Re-running without changes skips unchanged doc (no re-embedding)
    second = service.ingest_all()
    assert second.ingested_documents == 0
    assert second.updated_documents == 0
    assert second.skipped_documents == 3

    # Modifying the file triggers incremental update
    (wty_dir / "policy.txt").write_text(
        "[SYNTHETIC SAMPLE DATA] Warranty lasts 12 months with prepaid shipping.", encoding="utf-8"
    )
    third = service.ingest_all()
    assert third.updated_documents == 1
    assert third.chunks_removed >= 1


def _build_minimal_pdf(text: str) -> bytes:
    """Create a minimal valid single-page PDF containing `text` for pypdf tests."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def test_ingestion_extracts_valid_pdf(tmp_path: Path):
    manuals_dir = tmp_path / "manuals"
    manuals_dir.mkdir(parents=True)
    pdf_path = manuals_dir / "quick_start.pdf"
    pdf_path.write_bytes(_build_minimal_pdf("Series P400 printer warranty PDF sample text."))

    store = InMemoryVectorStore()
    service = IngestionService(
        data_dir=tmp_path,
        chunking_service=ChunkingService(chunk_size=1000, chunk_overlap=200),
        vector_store=store,
        valid_categories=["manuals"],
    )
    res = service.ingest_all()
    assert res.ingested_documents == 1
    assert res.failed_documents == 0
    hits = store.search("warranty PDF sample", top_k=1)
    assert len(hits) == 1
    assert "Series P400 printer warranty PDF sample text." in hits[0].content
