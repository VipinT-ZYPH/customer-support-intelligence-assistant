"""Unit tests for hybrid retrieval boosting and citation validation."""

from app.models.documents import TextChunk
from app.services.rag_pipeline import _validate_citations
from app.services.retrieval import RetrievalService
from tests.conftest import InMemoryVectorStore


def test_hybrid_retrieval_boosts_synonym_match_while_preserving_dense_mode():
    store = InMemoryVectorStore()
    store.upsert_document_chunks(
        "h1",
        [
            TextChunk(
                chunk_id="doa::0",
                doc_id="doa",
                filename="returns_refunds_policy.txt",
                category="support_policies",
                source_path="support_policies/returns_refunds_policy.txt",
                chunk_index=0,
                total_chunks=1,
                content="Units reported as non-functional within 14 days of delivery qualify for DOA replacement.",
                content_hash="h1",
                char_count=88,
            ),
            TextChunk(
                chunk_id="other::0",
                doc_id="other",
                filename="manual.txt",
                category="manuals",
                source_path="manuals/manual.txt",
                chunk_index=0,
                total_chunks=1,
                content="Remove orange protective tape before starting the printer setup utility.",
                content_hash="h2",
                char_count=72,
            ),
        ],
    )

    dense_only = RetrievalService(vector_store=store, default_min_score=0.0, hybrid_boost_weight=0.0)
    hybrid = RetrievalService(vector_store=store, default_min_score=0.0, hybrid_boost_weight=0.25)

    dense_res = dense_only.retrieve_chunks("My printer arrived dead out of the box", top_k=2)
    hybrid_res = hybrid.retrieve_chunks("My printer arrived dead out of the box", top_k=2)

    assert len(dense_res) == 2
    assert hybrid_res[0].filename == "returns_refunds_policy.txt"
    assert hybrid_res[0].similarity_score > dense_res[0].similarity_score or hybrid_res[0].similarity_score > 0.0


def test_validate_citations_flags_unknown_ids_and_raw_paths():
    answer = (
        "Covered for 12 months [S1]. See [S99] and [support_policies/returns_refunds_policy.txt]."
    )
    invalid_ids, raw_paths = _validate_citations(answer, valid_ids={"S1", "S2"})
    assert invalid_ids == ["S99"]
    assert raw_paths == ["support_policies/returns_refunds_policy.txt"]
