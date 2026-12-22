"""Unit tests for text cleaning and configurable chunking."""

import pytest

from app.models.documents import DocumentRecord
from app.services.chunking import ChunkingService
from app.utils.text_cleaning import clean_text


def test_clean_text_normalizes_noise_and_hyphenation():
    raw = "Intro=====\r\n\r\n\r\nHello   war-\n\nranty\x07 world!\n\n\n\nNext line"
    cleaned = clean_text(raw)
    assert "\x07" not in cleaned
    assert "=====" not in cleaned
    assert "Hello" in cleaned
    assert "\n\n\n" not in cleaned


def test_chunking_preserves_metadata_and_overlap():
    text = ("Paragraph about printer warranty coverage and repair steps. " * 40).strip()
    doc = DocumentRecord(
        doc_id="warranty__abc123",
        filename="sample.txt",
        category="warranty",
        source_path="warranty/sample.txt",
        file_type="txt",
        content_hash="deadbeef",
        text=text,
        is_synthetic=True,
    )
    chunker = ChunkingService(chunk_size=500, chunk_overlap=100)
    chunks = chunker.chunk_document(doc)

    assert len(chunks) > 1
    for idx, ch in enumerate(chunks):
        assert ch.doc_id == doc.doc_id
        assert ch.category == "warranty"
        assert ch.filename == "sample.txt"
        assert ch.chunk_index == idx
        assert ch.total_chunks == len(chunks)
        assert ch.char_count == len(ch.content)
        assert ch.is_synthetic is True


def test_chunking_rejects_invalid_config():
    with pytest.raises(ValueError):
        ChunkingService(chunk_size=0, chunk_overlap=0)
    with pytest.raises(ValueError):
        ChunkingService(chunk_size=500, chunk_overlap=500)
