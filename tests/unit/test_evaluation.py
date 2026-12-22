"""Unit tests for evaluation IR metrics calculations."""

from app.services.evaluation import _compute_ir_metrics, _is_abstention, _lexical_overlap_score


def test_ir_metrics_exact_calculation():
    retrieved = ["warranty.txt", "faq.txt", "manual.txt", "faq.txt", "policy.txt"]
    expected = ["manual.txt", "warranty.txt"]

    p_at_k, r_at_k, hit, mrr = _compute_ir_metrics(retrieved, expected, k=4)
    assert hit == 1.0
    assert mrr == 1.0
    assert r_at_k == 1.0
    assert p_at_k == 0.5


def test_ir_metrics_zero_when_no_expected_sources():
    assert _compute_ir_metrics(["warranty.txt"], [], k=5) == (0.0, 0.0, 0.0, 0.0)


def test_ir_metrics_handles_partial_recall_and_rank():
    retrieved = ["faq.txt", "manual.txt", "warranty.txt"]
    expected = ["warranty.txt", "policy.txt"]

    p_at_k, r_at_k, hit, mrr = _compute_ir_metrics(retrieved, expected, k=3)
    assert hit == 1.0
    assert r_at_k == 0.5
    assert p_at_k == round(1 / 3, 4)
    assert mrr == round(1 / 3, 4)


def test_lexical_overlap_and_abstention_helpers():
    assert _lexical_overlap_score("12 month warranty repair covered", "warranty repair 12 month") == 1.0
    assert _lexical_overlap_score("", "warranty repair") == 0.0
    assert _is_abstention("I could not find sufficient information in the knowledge base.") is True
    assert _is_abstention("Your printer has a 12-month warranty.") is False


def test_get_latest_report_sorts_by_timestamp_not_uuid(tmp_path):
    from app.models.evaluation import EvalSummary
    from app.services.evaluation import EvaluationService

    older = EvalSummary(
        run_id="zzzz9999",
        timestamp="2026-01-01T10:00:00+00:00",
        k=5,
        total_questions=1,
        run_generation=False,
        avg_precision_at_k=0.2,
        avg_recall_at_k=1.0,
        hit_rate=1.0,
        mrr=1.0,
        avg_context_relevance=0.5,
        avg_latency_ms=10.0,
        error_rate=0.0,
    )
    newer = older.model_copy(
        update={
            "run_id": "aaaa0001",
            "timestamp": "2026-12-22T12:00:00+00:00",
        }
    )
    (tmp_path / "eval_zzzz9999.json").write_text(older.model_dump_json(), encoding="utf-8")
    (tmp_path / "eval_aaaa0001.json").write_text(newer.model_dump_json(), encoding="utf-8")

    svc = EvaluationService(
        dataset_path=tmp_path / "missing.json",
        results_dir=tmp_path,
        retrieval_service=None,  # type: ignore[arg-type]
        mcp_service=None,  # type: ignore[arg-type]
        rag_pipeline=None,  # type: ignore[arg-type]
    )
    latest = svc.get_latest_report()
    assert latest is not None
    assert latest.run_id == "aaaa0001"
