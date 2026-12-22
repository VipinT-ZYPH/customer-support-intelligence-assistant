"""Integration tests covering all 7 FastAPI endpoints using isolated test doubles."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.dependencies import ServiceContainer, get_container
from app.main import create_app
from app.services.chunking import ChunkingService
from app.services.evaluation import EvaluationService
from app.services.ingestion import IngestionService
from app.services.mcp import MCPService
from app.services.rag_pipeline import RAGPipeline
from app.services.retrieval import RetrievalService
from tests.conftest import FakeEmbeddingService, FakeLLMProvider, InMemoryVectorStore


def _build_test_container(tmp_path: Path) -> ServiceContainer:
    from app.core.config import Settings

    settings = Settings(
        data_dir=Path("data"),
        chroma_db_dir=tmp_path / "chroma",
        eval_dataset_path=Path("evaluation/dataset.json"),
        eval_results_dir=tmp_path / "results",
        retrieval_min_score=0.05,
    )
    chunking = ChunkingService(chunk_size=1000, chunk_overlap=200)
    embeddings = FakeEmbeddingService()
    vector_store = InMemoryVectorStore(embedding_service=embeddings)
    ingestion = IngestionService(
        data_dir=settings.data_dir,
        chunking_service=chunking,
        vector_store=vector_store,
        valid_categories=settings.categories,
    )
    retrieval = RetrievalService(
        vector_store=vector_store,
        default_top_k=5,
        default_min_score=settings.retrieval_min_score,
    )
    mcp = MCPService(
        retrieval_service=retrieval,
        categories=settings.categories,
        per_category_k=2,
        max_context_chunks=8,
        default_min_score=settings.retrieval_min_score,
    )
    llm = FakeLLMProvider(
        response="Your printer is within the 12-month warranty [S1]. Complete troubleshooting steps first [S2]."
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


def test_cors_allows_vite_development_origin():
    client = TestClient(create_app())

    response = client.options(
        "/query",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

    fallback_origin_response = client.options(
        "/query",
        headers={
            "Origin": "http://127.0.0.1:5174",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert fallback_origin_response.status_code == 200
    assert fallback_origin_response.headers["access-control-allow-origin"] == "http://127.0.0.1:5174"


def test_full_api_lifecycle(tmp_path: Path):
    app = create_app()
    container = _build_test_container(tmp_path)
    app.dependency_overrides[get_container] = lambda: container
    client = TestClient(app)

    # 1. GET /health
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. GET /evaluation before any run -> 404
    assert client.get("/evaluation").status_code == 404

    # 3. POST /ingest
    ingest = client.post("/ingest", json={"force_reindex": False})
    assert ingest.status_code == 200
    body = ingest.json()
    assert body["ingested_documents"] == 10
    assert body["failed_documents"] == 0

    # Invalid category rejected with 400
    bad_ingest = client.post("/ingest", json={"categories": ["nonexistent"]})
    assert bad_ingest.status_code == 400

    # 4. GET /documents
    docs = client.get("/documents")
    assert docs.status_code == 200
    assert docs.json()["total_documents"] == 10

    # 5. POST /retrieval
    ret = client.post(
        "/retrieval",
        json={"query": "My printer has stopped working after eight months warranty", "top_k": 4},
    )
    assert ret.status_code == 200
    assert ret.json()["result_count"] > 0

    # 6. POST /query
    qry = client.post(
        "/query",
        json={
            "query": "My printer has stopped working. I purchased it eight months ago. Can I get it repaired under warranty?",
            "include_mcp_context": True,
        },
    )
    assert qry.status_code == 200
    qbody = qry.json()
    assert qbody["insufficient_context"] is False
    assert len(qbody["sources"]) > 0
    assert qbody["mcp_context_preview"] is not None

    # 7. POST /evaluation/run & GET /evaluation
    eval_run = client.post("/evaluation/run", json={"k": 5, "run_generation": False, "max_questions": 5})
    assert eval_run.status_code == 200
    assert eval_run.json()["total_questions"] == 5

    eval_get = client.get("/evaluation")
    assert eval_get.status_code == 200
    assert eval_get.json()["run_id"] == eval_run.json()["run_id"]


def test_api_validation_abstention_and_degraded_health(tmp_path: Path):
    app = create_app()
    container = _build_test_container(tmp_path)
    container.llm_provider = FakeLLMProvider(available=False)
    container.rag_pipeline.llm_provider = container.llm_provider
    app.dependency_overrides[get_container] = lambda: container
    client = TestClient(app)

    # Degraded health when LLM is unreachable
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "degraded"
    assert health.json()["llm"]["healthy"] is False

    # Input validation returns 422
    assert client.post("/retrieval", json={"query": "a"}).status_code == 422
    assert client.post("/retrieval", json={"query": "warranty", "top_k": 0}).status_code == 422
    assert client.post("/query", json={"query": "x"}).status_code == 422

    # Invalid category filter returns 400
    assert client.post("/retrieval", json={"query": "warranty", "category": "bogus"}).status_code == 400

    # Empty vector store -> safe abstention without calling LLM
    qry = client.post("/query", json={"query": "Can I pay using cryptocurrency?"})
    assert qry.status_code == 200
    body = qry.json()
    assert body["insufficient_context"] is True
    assert body["sources"] == []
    assert container.llm_provider.last_context is None
