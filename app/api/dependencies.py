"""Dependency wiring for FastAPI routes using a clean application container."""

from dataclasses import dataclass
from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.chunking import ChunkingService
from app.services.embeddings import EmbeddingService
from app.services.evaluation import EvaluationService
from app.services.ingestion import IngestionService
from app.services.llm import LLMProvider, create_llm_provider
from app.services.mcp import MCPService
from app.services.rag_pipeline import RAGPipeline
from app.services.retrieval import RetrievalService
from app.services.vector_store import VectorStoreService


@dataclass
class ServiceContainer:
    """Holds singleton service instances shared across FastAPI requests."""

    settings: Settings
    chunking_service: ChunkingService
    embedding_service: EmbeddingService
    vector_store: VectorStoreService
    ingestion_service: IngestionService
    retrieval_service: RetrievalService
    mcp_service: MCPService
    llm_provider: LLMProvider
    rag_pipeline: RAGPipeline
    evaluation_service: EvaluationService


def build_container(settings: Settings) -> ServiceContainer:
    """Construct the full service graph from Settings."""
    chunking = ChunkingService(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    embeddings = EmbeddingService(
        model_name=settings.embedding_model_name,
        device=settings.embedding_device,
    )
    vector_store = VectorStoreService(
        persist_dir=settings.chroma_db_dir,
        collection_name=settings.chroma_collection_name,
        embedding_service=embeddings,
    )
    ingestion = IngestionService(
        data_dir=settings.data_dir,
        chunking_service=chunking,
        vector_store=vector_store,
        valid_categories=settings.categories,
    )
    retrieval = RetrievalService(
        vector_store=vector_store,
        default_top_k=settings.retrieval_top_k,
        default_min_score=settings.retrieval_min_score,
        hybrid_boost_weight=settings.retrieval_hybrid_boost_weight,
    )
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=settings.categories,
        per_category_k=settings.retrieval_per_category_k,
        max_context_chunks=settings.mcp_max_context_chunks,
        dedup_threshold=settings.mcp_dedup_similarity_threshold,
        enable_conflict_detection=settings.mcp_enable_conflict_detection,
        default_min_score=settings.retrieval_min_score,
    )
    llm = create_llm_provider(
        provider_name=settings.llm_provider,
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        num_ctx=settings.llm_num_ctx,
        keep_alive=settings.ollama_keep_alive,
    )
    rag_pipeline = RAGPipeline(mcp_service=mcp, llm_provider=llm)
    evaluation = EvaluationService(
        dataset_path=settings.eval_dataset_path,
        results_dir=settings.eval_results_dir,
        retrieval_service=retrieval,
        mcp_service=mcp,
        rag_pipeline=rag_pipeline,
    )
    return ServiceContainer(
        settings=settings,
        chunking_service=chunking,
        embedding_service=embeddings,
        vector_store=vector_store,
        ingestion_service=ingestion,
        retrieval_service=retrieval,
        mcp_service=mcp,
        llm_provider=llm,
        rag_pipeline=rag_pipeline,
        evaluation_service=evaluation,
    )


@lru_cache(maxsize=1)
def get_container() -> ServiceContainer:
    """Return cached production ServiceContainer."""
    return build_container(get_settings())
