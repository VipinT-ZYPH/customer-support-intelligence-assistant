"""Evaluation service measuring IR metrics and grounded generation quality."""

from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Dict, List, Optional
import uuid

from app.core.exceptions import EvaluationError
from app.core.logging import get_logger
from app.models.evaluation import EvalItemResult, EvalQuestion, EvalSummary
from app.services.mcp import MCPService
from app.services.rag_pipeline import RAGPipeline
from app.services.retrieval import RetrievalService

logger = get_logger(__name__)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "your", "you", "about",
    "into", "what", "when", "where", "how", "does", "should", "under", "within",
}
_ABSTAIN_PHRASES = (
    "could not find",
    "do not have",
    "does not contain",
    "not specified",
    "no information",
    "insufficient information",
    "not mentioned",
    "cannot confirm",
)


def _content_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) > 2 and t not in _STOPWORDS}


def _lexical_overlap_score(candidate: str, reference: str) -> float:
    """Compute token overlap recall of `candidate` relative to `reference`."""
    ref_tokens = _content_tokens(reference)
    if not ref_tokens:
        return 1.0
    cand_tokens = _content_tokens(candidate)
    if not cand_tokens:
        return 0.0
    return round(len(cand_tokens & ref_tokens) / len(ref_tokens), 4)


def _is_abstention(text: str) -> bool:
    lowered = text.lower()
    return any(p in lowered for p in _ABSTAIN_PHRASES)


def _compute_ir_metrics(
    retrieved_filenames: List[str],
    expected_filenames: List[str],
    k: int,
) -> tuple[float, float, float, float]:
    """Compute Precision@K, Recall@K, Hit Rate, and Reciprocal Rank on unique doc filenames."""
    if not expected_filenames:
        # For missing-info questions there are no expected ground-truth documents
        return 0.0, 0.0, 0.0, 0.0

    # Deduplicate preserving rank order
    ranked_unique: List[str] = []
    for name in retrieved_filenames:
        if name not in ranked_unique:
            ranked_unique.append(name)
    top_k_docs = ranked_unique[:k]
    expected_set = set(expected_filenames)

    hits = [d for d in top_k_docs if d in expected_set]
    precision_at_k = len(hits) / k if k > 0 else 0.0
    recall_at_k = len(set(hits)) / len(expected_set)
    hit_rate = 1.0 if hits else 0.0

    mrr = 0.0
    for rank, doc in enumerate(top_k_docs, start=1):
        if doc in expected_set:
            mrr = 1.0 / rank
            break

    return (
        round(precision_at_k, 4),
        round(recall_at_k, 4),
        round(hit_rate, 4),
        round(mrr, 4),
    )


class EvaluationService:
    """Loads ground-truth questions, executes evaluations, and persists JSON reports."""

    def __init__(
        self,
        dataset_path: Path,
        results_dir: Path,
        retrieval_service: RetrievalService,
        mcp_service: MCPService,
        rag_pipeline: RAGPipeline,
    ) -> None:
        self.dataset_path = Path(dataset_path)
        self.results_dir = Path(results_dir)
        self.retrieval_service = retrieval_service
        self.mcp_service = mcp_service
        self.rag_pipeline = rag_pipeline

    def load_dataset(self) -> List[EvalQuestion]:
        if not self.dataset_path.exists():
            raise EvaluationError(f"Evaluation dataset not found: {self.dataset_path}", status_code=404)
        try:
            raw = json.loads(self.dataset_path.read_text(encoding="utf-8"))
            return [EvalQuestion(**item) for item in raw]
        except Exception as exc:
            raise EvaluationError(f"Failed to parse evaluation dataset: {exc}") from exc

    def get_latest_report(self) -> Optional[EvalSummary]:
        if not self.results_dir.exists():
            return None
        files = list(self.results_dir.glob("eval_*.json"))
        if not files:
            return None

        # Sort by parsed report timestamp (fallback to file mtime), never random UUID filename
        best_summary: Optional[EvalSummary] = None
        best_key: tuple[str, float] = ("", -1.0)
        for path in files:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                summary = EvalSummary(**data)
                key = (summary.timestamp or "", path.stat().st_mtime)
                if key > best_key:
                    best_key = key
                    best_summary = summary
            except Exception as exc:
                logger.error("Failed to read eval report %s: %s", path, exc)
        return best_summary

    def run_evaluation(
        self,
        k: int = 5,
        run_generation: bool = False,
        max_questions: Optional[int] = None,
    ) -> EvalSummary:
        questions = self.load_dataset()
        if max_questions is not None:
            questions = questions[:max_questions]

        run_id = uuid.uuid4().hex[:8]
        items: List[EvalItemResult] = []
        errors = 0

        for q in questions:
            start = time.perf_counter()
            try:
                retrieved = self.retrieval_service.retrieve_chunks(query=q.question, top_k=k, min_score=0.0)
                retrieved_sources = [c.filename for c in retrieved]
                retrieved_cats = sorted({c.category for c in retrieved})
                p_at_k, r_at_k, hit, rr = _compute_ir_metrics(retrieved_sources, q.expected_sources, k)

                context_text = " ".join(c.content for c in retrieved)
                context_relevance = (
                    round(sum(c.similarity_score for c in retrieved) / len(retrieved), 4)
                    if retrieved
                    else 0.0
                )

                mcp_ctx = self.mcp_service.build_context(query=q.question)
                conflict_detected = len(mcp_ctx.conflicts) > 0

                faithfulness: Optional[float] = None
                answer_relevance: Optional[float] = None
                generated_answer: Optional[str] = None
                abstained_properly: Optional[bool] = None

                if run_generation:
                    resp = self.rag_pipeline.answer_query(query=q.question)
                    generated_answer = resp.answer
                    faithfulness = _lexical_overlap_score(
                        candidate=" ".join(s.excerpt for s in resp.sources) + " " + context_text,
                        reference=resp.answer,
                    )
                    if q.should_abstain:
                        abstained_properly = resp.insufficient_context or _is_abstention(resp.answer)
                        answer_relevance = 1.0 if abstained_properly else 0.0
                    else:
                        answer_relevance = _lexical_overlap_score(resp.answer, q.expected_answer)
                        abstained_properly = not resp.insufficient_context

                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                items.append(
                    EvalItemResult(
                        id=q.id,
                        question=q.question,
                        question_type=q.question_type,
                        retrieved_sources=retrieved_sources,
                        retrieved_categories=retrieved_cats,
                        precision_at_k=p_at_k,
                        recall_at_k=r_at_k,
                        hit_rate=hit,
                        mrr=rr,
                        faithfulness=faithfulness,
                        answer_relevance=answer_relevance,
                        context_relevance=context_relevance,
                        latency_ms=latency_ms,
                        generated_answer=generated_answer,
                        conflict_detected=conflict_detected,
                        abstained_properly=abstained_properly,
                    )
                )
            except Exception as exc:
                errors += 1
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.error("Evaluation failed for %s: %s", q.id, exc)
                items.append(
                    EvalItemResult(
                        id=q.id,
                        question=q.question,
                        question_type=q.question_type,
                        retrieved_sources=[],
                        retrieved_categories=[],
                        precision_at_k=0.0,
                        recall_at_k=0.0,
                        hit_rate=0.0,
                        mrr=0.0,
                        context_relevance=0.0,
                        latency_ms=latency_ms,
                        error=str(exc),
                    )
                )

        # Aggregate IR metrics across questions with ground-truth source expectations
        ir_items = [
            it for it, q in zip(items, questions) if q.expected_sources and it.error is None
        ]

        # Compute chunk-level MRR alongside doc-dedup MRR
        chunk_rrs: List[float] = []
        for it, q in zip(items, questions):
            if not q.expected_sources or it.error is not None:
                continue
            exp_set = set(q.expected_sources)
            rr_val = 0.0
            for rank, src in enumerate(it.retrieved_sources[:k], start=1):
                if src in exp_set:
                    rr_val = 1.0 / rank
                    break
            chunk_rrs.append(round(rr_val, 4))

        # Compute true conflict precision / recall / F1 against ground-truth `has_conflict`
        tp = sum(1 for it, q in zip(items, questions) if q.has_conflict and it.conflict_detected)
        fp = sum(1 for it, q in zip(items, questions) if (not q.has_conflict) and it.conflict_detected)
        fn = sum(1 for it, q in zip(items, questions) if q.has_conflict and (not it.conflict_detected))
        conflict_precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        conflict_recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        conflict_f1 = (
            round(2 * conflict_precision * conflict_recall / (conflict_precision + conflict_recall), 4)
            if (conflict_precision + conflict_recall) > 0
            else 0.0
        )

        def _avg(vals: List[float]) -> float:
            return round(sum(vals) / len(vals), 4) if vals else 0.0

        faith_vals = [it.faithfulness for it in items if it.faithfulness is not None]
        ans_rel_vals = [it.answer_relevance for it in items if it.answer_relevance is not None]

        # Breakdown by question type
        grouped: Dict[str, List[EvalItemResult]] = defaultdict(list)
        for it in items:
            grouped[it.question_type].append(it)
        breakdown: Dict[str, Dict[str, float]] = {}
        for qtype, group in grouped.items():
            breakdown[qtype] = {
                "count": float(len(group)),
                "avg_precision_at_k": _avg([g.precision_at_k for g in group]),
                "avg_recall_at_k": _avg([g.recall_at_k for g in group]),
                "hit_rate": _avg([g.hit_rate for g in group]),
                "mrr": _avg([g.mrr for g in group]),
                "avg_context_relevance": _avg([g.context_relevance for g in group]),
                "conflict_detection_rate": _avg([1.0 if g.conflict_detected else 0.0 for g in group]),
            }

        summary = EvalSummary(
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            k=k,
            total_questions=len(questions),
            run_generation=run_generation,
            model_used=self.rag_pipeline.llm_provider.model_name if run_generation else None,
            avg_precision_at_k=_avg([i.precision_at_k for i in ir_items]),
            avg_recall_at_k=_avg([i.recall_at_k for i in ir_items]),
            hit_rate=_avg([i.hit_rate for i in ir_items]),
            mrr=_avg([i.mrr for i in ir_items]),
            chunk_mrr=_avg(chunk_rrs),
            avg_context_relevance=_avg([i.context_relevance for i in items]),
            avg_faithfulness=_avg(faith_vals) if faith_vals else None,
            avg_answer_relevance=_avg(ans_rel_vals) if ans_rel_vals else None,
            conflict_precision=conflict_precision,
            conflict_recall=conflict_recall,
            conflict_f1=conflict_f1,
            false_positive_conflicts=fp,
            avg_latency_ms=_avg([i.latency_ms for i in items]),
            error_rate=round(errors / len(questions), 4) if questions else 0.0,
            breakdown_by_type=breakdown,
            items=items,
        )

        self.results_dir.mkdir(parents=True, exist_ok=True)
        out_path = self.results_dir / f"eval_{run_id}.json"
        out_path.write_text(summary.model_dump_json(indent=2), encoding="utf-8")
        logger.info("Saved evaluation report to %s", out_path)
        return summary
