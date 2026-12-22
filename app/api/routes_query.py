"""Semantic retrieval and end-to-end RAG + MCP query endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ServiceContainer, get_container
from app.models.query import QueryRequest, QueryResponse
from app.models.retrieval import RetrievalRequest, RetrievalResponse

router = APIRouter(tags=["Query & Retrieval"])


@router.post(
    "/retrieval",
    response_model=RetrievalResponse,
    summary="Retrieve relevant chunks with similarity scores and metadata",
)
def retrieve(
    request: RetrievalRequest,
    container: ServiceContainer = Depends(get_container),
) -> RetrievalResponse:
    if request.category and request.category not in container.settings.categories:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid category '{request.category}'. Allowed: {container.settings.categories}",
        )
    return container.retrieval_service.retrieve(
        query=request.query,
        top_k=request.top_k,
        category=request.category,
        min_score=request.min_score,
    )


@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Answer a customer query using Multi-Contextual Prompting (MCP) and LLM",
)
def query_assistant(
    request: QueryRequest,
    container: ServiceContainer = Depends(get_container),
) -> QueryResponse:
    return container.rag_pipeline.answer_query(
        query=request.query,
        top_k_per_category=request.top_k_per_category,
        min_score=request.min_score,
        include_mcp_context=request.include_mcp_context,
    )
