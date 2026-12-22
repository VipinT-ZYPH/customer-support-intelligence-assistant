"""Evaluation inspection and execution endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import ServiceContainer, get_container
from app.models.evaluation import EvalRunRequest, EvalSummary

router = APIRouter(tags=["Evaluation"])


@router.get(
    "/evaluation",
    response_model=EvalSummary,
    summary="Retrieve the latest persisted evaluation report",
)
def get_evaluation(
    container: ServiceContainer = Depends(get_container),
) -> EvalSummary:
    report = container.evaluation_service.get_latest_report()
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation report found yet. Run POST /evaluation/run first.",
        )
    return report


@router.post(
    "/evaluation/run",
    response_model=EvalSummary,
    summary="Execute the evaluation dataset and persist metrics",
)
def run_evaluation(
    request: EvalRunRequest = EvalRunRequest(),
    container: ServiceContainer = Depends(get_container),
) -> EvalSummary:
    return container.evaluation_service.run_evaluation(
        k=request.k,
        run_generation=request.run_generation,
        max_questions=request.max_questions,
    )
