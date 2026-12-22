"""Pydantic schemas for evaluation dataset, per-item results, and summaries."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class EvalQuestion(BaseModel):
    """Single ground-truth evaluation question."""

    id: str
    question: str
    question_type: str = Field(
        description="single_source | multi_source | conflict | missing_info | policy_interpretation"
    )
    expected_categories: List[str] = Field(default_factory=list)
    expected_sources: List[str] = Field(
        default_factory=list,
        description="Expected source filenames (empty for missing_info).",
    )
    expected_answer: str
    key_facts: List[str] = Field(default_factory=list)
    should_abstain: bool = False
    has_conflict: bool = False


class EvalItemResult(BaseModel):
    """Measured evaluation result for a single question."""

    id: str
    question: str
    question_type: str
    retrieved_sources: List[str]
    retrieved_categories: List[str]
    precision_at_k: float
    recall_at_k: float
    hit_rate: float
    mrr: float
    faithfulness: Optional[float] = None
    answer_relevance: Optional[float] = None
    context_relevance: float
    latency_ms: float
    error: Optional[str] = None
    generated_answer: Optional[str] = None
    conflict_detected: bool = False
    abstained_properly: Optional[bool] = None


class EvalSummary(BaseModel):
    """Aggregated evaluation report."""

    run_id: str
    timestamp: str
    k: int
    total_questions: int
    run_generation: bool
    model_used: Optional[str] = None
    avg_precision_at_k: float
    avg_recall_at_k: float
    hit_rate: float
    mrr: float
    chunk_mrr: float = 0.0
    avg_context_relevance: float
    avg_faithfulness: Optional[float] = None
    avg_answer_relevance: Optional[float] = None
    conflict_precision: float = 0.0
    conflict_recall: float = 0.0
    conflict_f1: float = 0.0
    false_positive_conflicts: int = 0
    avg_latency_ms: float
    error_rate: float
    breakdown_by_type: Dict[str, Dict[str, float]] = Field(default_factory=dict)
    items: List[EvalItemResult] = Field(default_factory=list)


class EvalRunRequest(BaseModel):
    """Request schema for POST /evaluation/run."""

    k: int = Field(default=5, ge=1, le=20)
    run_generation: bool = Field(
        default=False,
        description="When true, also run full LLM generation to compute faithfulness & answer relevance.",
    )
    max_questions: Optional[int] = Field(
        default=None,
        ge=1,
        le=100,
        description="Optional cap for quick smoke evaluations.",
    )
