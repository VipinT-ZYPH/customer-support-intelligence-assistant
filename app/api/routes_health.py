"""Health check endpoint."""

from fastapi import APIRouter, Depends

from app.api.dependencies import ServiceContainer, get_container

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check service, vector DB, and LLM readiness")
def health_check(container: ServiceContainer = Depends(get_container)) -> dict:
    llm_ok, llm_detail = container.llm_provider.is_available()
    try:
        chunk_count = container.vector_store.count()
        vector_ok = True
        vector_detail = f"ChromaDB ready ({chunk_count} indexed chunks)."
    except Exception as exc:
        chunk_count = 0
        vector_ok = False
        vector_detail = f"ChromaDB error: {exc}"

    overall_status = "ok" if (vector_ok and llm_ok) else "degraded"
    return {
        "status": overall_status,
        "app_name": container.settings.app_name,
        "environment": container.settings.app_env,
        "vector_store": {
            "healthy": vector_ok,
            "indexed_chunks": chunk_count,
            "detail": vector_detail,
        },
        "embedding_model": {
            "name": container.settings.embedding_model_name,
            "loaded": container.embedding_service.is_loaded,
        },
        "llm": {
            "healthy": llm_ok,
            "provider": container.settings.llm_provider,
            "model": container.llm_provider.model_name,
            "detail": llm_detail,
        },
    }
