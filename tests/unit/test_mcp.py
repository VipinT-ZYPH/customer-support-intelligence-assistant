"""Unit tests for the explicit Multi-Contextual Prompting (MCP) engine."""

from app.models.documents import TextChunk
from app.services.mcp import MCPService
from app.services.retrieval import RetrievalService
from tests.conftest import InMemoryVectorStore


def _make_chunk(doc_id: str, filename: str, category: str, content: str) -> TextChunk:
    return TextChunk(
        chunk_id=f"{doc_id}::chunk_0000",
        doc_id=doc_id,
        filename=filename,
        category=category,
        source_path=f"{category}/{filename}",
        chunk_index=0,
        total_chunks=1,
        content=content,
        content_hash=f"hash-{doc_id}",
        char_count=len(content),
    )


def test_mcp_combines_categories_deduplicates_and_detects_conflicts():
    store = InMemoryVectorStore()
    store.upsert_document_chunks(
        "h1",
        [
            _make_chunk(
                "pol1",
                "returns_policy.txt",
                "support_policies",
                "Official policy: standard return window is 30 days from delivery. "
                "Live phone support hours are Monday to Friday, 08:00 to 18:00 local time.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h2",
        [
            _make_chunk(
                "faq1",
                "old_faq.txt",
                "faqs",
                "Standard return window is 14 days from delivery. "
                "Phone support is available 24/7 every day.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h3",
        [
            _make_chunk(
                "faq2",
                "dup_faq.txt",
                "faqs",
                "Standard return window is 14 days from delivery. "
                "Phone support is available 24/7 every day.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h4",
        [
            _make_chunk(
                "wty1",
                "warranty.txt",
                "warranty",
                "Limited hardware warranty lasts 12 months. No replacement fee applies during first 12 months.",
            )
        ],
    )

    retrieval = RetrievalService(vector_store=store, default_top_k=5, default_min_score=0.05)
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=["manuals", "troubleshooting", "warranty", "faqs", "support_policies"],
        per_category_k=2,
        max_context_chunks=8,
        dedup_threshold=0.85,
        enable_conflict_detection=True,
        default_min_score=0.05,
    )

    ctx = mcp.build_context("What is the return window and when is phone support available?")
    assert ctx.detected_intent == "returns_policy"
    assert "support_policies" in ctx.categories_covered
    assert "faqs" in ctx.categories_covered
    assert ctx.deduplicated_removed_count >= 1
    conflict_topics = {c.topic for c in ctx.conflicts}
    assert "return_window" in conflict_topics
    assert "support_hours" in conflict_topics
    assert "SOURCE CONFLICTS DETECTED" in ctx.formatted_context


def test_mcp_reports_insufficient_context_when_store_is_empty():
    store = InMemoryVectorStore()
    retrieval = RetrievalService(vector_store=store, default_top_k=5, default_min_score=0.25)
    mcp = MCPService(retrieval_service=retrieval)

    ctx = mcp.build_context("Can I pay with cryptocurrency?")
    assert ctx.has_sufficient_context is False
    assert ctx.low_confidence is True
    assert ctx.selected_chunks == []


def test_mcp_suppresses_unrelated_conflict_topics():
    store = InMemoryVectorStore()
    store.upsert_document_chunks(
        "h1",
        [
            _make_chunk(
                "pol1",
                "returns_policy.txt",
                "support_policies",
                "Standard return window is 30 days. Ink cartridge care instructions apply.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h2",
        [
            _make_chunk(
                "faq1",
                "old_faq.txt",
                "faqs",
                "Standard return window is 14 days. Ink cartridge installation steps.",
            )
        ],
    )
    retrieval = RetrievalService(vector_store=store, default_top_k=5, default_min_score=0.01)
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=["support_policies", "faqs"],
        per_category_k=2,
        default_min_score=0.01,
    )

    unrelated = mcp.build_context("How do I install ink cartridges?")
    assert unrelated.conflicts == []

    related = mcp.build_context("How many days is the return window?")
    assert len(related.conflicts) == 1
    assert related.conflicts[0].topic == "return_window"
    assert related.conflicts[0].authoritative_category == "support_policies"


def test_mcp_authority_ranking_orders_official_policy_above_faq():
    store = InMemoryVectorStore()
    store.upsert_document_chunks(
        "h1",
        [
            _make_chunk(
                "faq1",
                "faq.txt",
                "faqs",
                "Printer warranty repair coverage lasts 12 months with receipt. See FAQ notes.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h2",
        [
            _make_chunk(
                "wty1",
                "warranty.txt",
                "warranty",
                "Printer warranty repair coverage lasts 12 months with receipt.",
            )
        ],
    )
    retrieval = RetrievalService(vector_store=store, default_top_k=5, default_min_score=0.01)
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=["warranty", "faqs"],
        per_category_k=2,
        dedup_threshold=0.99,  # keep both to verify ranking order
        default_min_score=0.01,
    )

    ctx = mcp.build_context("Can I get my printer repaired under warranty?")
    assert ctx.detected_intent == "warranty_claim"
    assert ctx.selected_chunks[0].category == "warranty"
    assert ctx.selected_chunks[0].authority_weight > ctx.selected_chunks[1].authority_weight


def test_mcp_does_not_flag_replacement_fee_for_ink_cartridge_question():
    store = InMemoryVectorStore()
    store.upsert_document_chunks(
        "h1",
        [
            _make_chunk(
                "wty1",
                "warranty.txt",
                "warranty",
                "No replacement fee applies during the first 12 months for defects. Ink cartridges are consumables.",
            )
        ],
    )
    store.upsert_document_chunks(
        "h2",
        [
            _make_chunk(
                "faq1",
                "faq.txt",
                "faqs",
                "An express replacement fee of $25 applies to warranty replacements. Ink cartridge prices vary.",
            )
        ],
    )
    retrieval = RetrievalService(vector_store=store, default_top_k=5, default_min_score=0.01)
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=["warranty", "faqs"],
        per_category_k=2,
        default_min_score=0.01,
    )

    # Ink cartridge pricing query should NOT trigger a replacement_fee conflict
    ink_ctx = mcp.build_context("What is the price of a replacement ink cartridge pack?")
    assert ink_ctx.conflicts == []

    # Actual replacement fee query SHOULD trigger the conflict
    fee_ctx = mcp.build_context("Is there an express replacement fee for a warranty replacement?")
    assert len(fee_ctx.conflicts) == 1
    assert fee_ctx.conflicts[0].topic == "replacement_fee"
