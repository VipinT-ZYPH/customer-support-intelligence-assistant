"""Document listing and ingestion endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ServiceContainer, get_container
from app.models.documents import DocumentListResponse, IngestRequest, IngestResponse

router = APIRouter(tags=["Documents"])


@router.get(
    "/documents",
    response_model=DocumentListResponse,
    summary="List indexed documents and chunk counts by category",
)
def list_documents(
    container: ServiceContainer = Depends(get_container),
) -> DocumentListResponse:
    return container.vector_store.list_documents()


@router.post(
    "/ingest",
    response_model=IngestResponse,
    summary="Ingest PDF/TXT knowledge-base documents incrementally",
)
def ingest_documents(
    request: IngestRequest = IngestRequest(),
    container: ServiceContainer = Depends(get_container),
) -> IngestResponse:
    if request.categories:
        invalid = [c for c in request.categories if c not in container.settings.categories]
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid category(ies): {invalid}. Allowed: {container.settings.categories}",
            )
    return container.ingestion_service.ingest_all(
        categories=request.categories,
        force_reindex=request.force_reindex,
    )
