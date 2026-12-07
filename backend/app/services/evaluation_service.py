import json
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import EvaluationRecord, LLMInteraction, ObservabilityTrace
from app.schemas.evaluation import (
    BenchmarkCaseOut,
    BenchmarkHistoryItem,
    BenchmarkHistoryResponse,
    BenchmarkRunRequest,
    BenchmarkRunResponse,
    EvaluateRequest,
    EvaluationHistoryResponse,
    EvaluationRecordOut,
    EvaluationSummaryResponse,
)
from app.services import langfuse_service
from app.services.deepeval_service import (
    BENCHMARK_TEST_CASES,
    DeepEvalConfigError,
    evaluate_with_deepeval,
)


def _to_eval_out(row: EvaluationRecord) -> EvaluationRecordOut:
    try:
        metric_status = json.loads(row.metric_status_json or "{}")
        if not isinstance(metric_status, dict):
            metric_status = {}
    except json.JSONDecodeError:
        metric_status = {}

    return EvaluationRecordOut(
        id=row.id,
        interaction_id=row.interaction_id,
        benchmark_run_id=row.benchmark_run_id,
        is_benchmark=row.is_benchmark,
        category=row.category,
        created_at=row.created_at,
        run_name=row.run_name,
        judge_model=row.judge_model,
        input_prompt=row.input_prompt,
        actual_output=row.actual_output,
        retrieval_context=row.retrieval_context,
        expected_output=row.expected_output,
        faithfulness_score=row.faithfulness_score,
        faithfulness_reason=row.faithfulness_reason,
        answer_relevance_score=row.answer_relevance_score,
        answer_relevance_reason=row.answer_relevance_reason,
        hallucination_score=row.hallucination_score,
        factual_agreement_score=(
            round(max(0.0, min(1.0, 1.0 - row.hallucination_score)), 4)
            if row.hallucination_score is not None
            else None
        ),
        hallucination_reason=row.hallucination_reason,
        factual_grounding_status=row.factual_grounding_status,
        metric_status=metric_status,
        passed=row.passed,
        status=row.status,
        duration_ms=row.duration_ms,
        trace_id=row.trace_id,
        error_message=row.error_message,
    )


def run_evaluation(
    db: Session,
    payload: EvaluateRequest,
    benchmark_run_id: Optional[str] = None,
    is_benchmark: bool = False,
) -> EvaluationRecordOut:
    try:
        outcome = evaluate_with_deepeval(
            input_prompt=payload.input_prompt,
            actual_output=payload.actual_output,
            retrieval_context=payload.retrieval_context,
            expected_output=payload.expected_output,
            faithfulness_threshold=payload.faithfulness_threshold,
            relevance_threshold=payload.relevance_threshold,
            hallucination_threshold=payload.hallucination_threshold,
        )
    except DeepEvalConfigError as exc:
        eval_meta = {
            "run_name": payload.run_name,
            "category": payload.category,
            "error": str(exc),
        }
        emit_res = langfuse_service.emit_evaluation_trace(
            run_name=payload.run_name,
            judge_model=settings.gemini_model,
            input_prompt=payload.input_prompt,
            actual_output=payload.actual_output,
            faithfulness_score=None,
            answer_relevance_score=None,
            hallucination_score=None,
            passed=False,
            status="failed",
            metadata=eval_meta,
        )
        db.add(
            ObservabilityTrace(
                interaction_id=payload.interaction_id,
                trace_id=emit_res.trace_id,
                operation="evaluation",
                trace_name=f"deepeval-{payload.run_name}",
                model_name=settings.gemini_model,
                status="error",
                total_latency_ms=0.0,
                langfuse_url=emit_res.langfuse_url,
                langfuse_synced=emit_res.langfuse_synced,
                sync_status=emit_res.sync_status,
                sync_error=emit_res.sync_error,
                metadata_json=json.dumps(eval_meta),
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": str(exc),
                "subsystem": "deepeval",
            },
        ) from exc

    record_id = str(uuid.uuid4())
    linked_trace_id: Optional[str] = None
    if payload.interaction_id:
        linked_interaction = db.get(LLMInteraction, payload.interaction_id)
        if linked_interaction and linked_interaction.trace_id:
            linked_trace_id = linked_interaction.trace_id

    eval_meta = {
        "evaluation_id": record_id,
        "run_name": payload.run_name,
        "category": payload.category,
        "passed": outcome.passed,
        "faithfulness": outcome.faithfulness_score,
        "answer_relevancy": outcome.answer_relevance_score,
        "hallucination_risk": outcome.hallucination_score,
        "factual_grounding_status": outcome.factual_grounding_status,
    }
    emit_res = langfuse_service.emit_evaluation_trace(
        run_name=payload.run_name,
        judge_model=outcome.judge_model,
        input_prompt=payload.input_prompt,
        actual_output=payload.actual_output,
        faithfulness_score=outcome.faithfulness_score,
        answer_relevance_score=outcome.answer_relevance_score,
        hallucination_score=outcome.hallucination_score,
        passed=outcome.passed,
        status=outcome.status,
        linked_trace_id=linked_trace_id,
        metadata=eval_meta,
    )

    local_trace_id = (
        f"{emit_res.trace_id}-eval-{record_id[:8]}"
        if linked_trace_id
        else emit_res.trace_id
    )

    record = EvaluationRecord(
        id=record_id,
        interaction_id=payload.interaction_id,
        benchmark_run_id=benchmark_run_id,
        is_benchmark=is_benchmark,
        category=payload.category,
        run_name=payload.run_name,
        judge_model=outcome.judge_model,
        input_prompt=payload.input_prompt,
        actual_output=payload.actual_output,
        retrieval_context=payload.retrieval_context,
        expected_output=payload.expected_output,
        faithfulness_score=outcome.faithfulness_score,
        faithfulness_reason=outcome.faithfulness_reason,
        answer_relevance_score=outcome.answer_relevance_score,
        answer_relevance_reason=outcome.answer_relevance_reason,
        hallucination_score=outcome.hallucination_score,
        hallucination_reason=outcome.hallucination_reason,
        factual_grounding_status=outcome.factual_grounding_status,
        metric_status_json=json.dumps(outcome.metric_status),
        passed=outcome.passed,
        status=outcome.status,
        duration_ms=outcome.duration_ms,
        trace_id=emit_res.trace_id,
        error_message=outcome.error_message,
    )
    db.add(record)
    db.add(
        ObservabilityTrace(
            interaction_id=payload.interaction_id,
            trace_id=local_trace_id,
            operation="evaluation",
            trace_name=f"deepeval-{payload.run_name}",
            model_name=outcome.judge_model,
            status="error" if outcome.status == "failed" else "success",
            total_latency_ms=outcome.duration_ms,
            langfuse_url=emit_res.langfuse_url,
            langfuse_synced=emit_res.langfuse_synced,
            sync_status=emit_res.sync_status,
            sync_error=emit_res.sync_error,
            metadata_json=json.dumps(eval_meta),
        )
    )
    db.commit()
    db.refresh(record)
    return _to_eval_out(record)


def get_evaluation_history(
    db: Session,
    search: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> EvaluationHistoryResponse:
    base_query = select(EvaluationRecord)
    count_query = select(func.count(EvaluationRecord.id))

    if category and category != "all":
        base_query = base_query.where(EvaluationRecord.category == category)
        count_query = count_query.where(EvaluationRecord.category == category)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = or_(
            EvaluationRecord.run_name.ilike(pattern),
            EvaluationRecord.input_prompt.ilike(pattern),
            EvaluationRecord.actual_output.ilike(pattern),
            EvaluationRecord.category.ilike(pattern),
        )
        base_query = base_query.where(cond)
        count_query = count_query.where(cond)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        base_query.order_by(desc(EvaluationRecord.created_at))
        .offset(offset)
        .limit(limit)
    ).all()

    return EvaluationHistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_eval_out(row) for row in rows],
    )


def get_evaluation_summary(db: Session) -> EvaluationSummaryResponse:
    total_runs = db.scalar(select(func.count(EvaluationRecord.id))) or 0
    completed_runs = (
        db.scalar(
            select(func.count(EvaluationRecord.id)).where(
                EvaluationRecord.status.in_(["completed", "partial"])
            )
        )
        or 0
    )
    failed_runs = (
        db.scalar(
            select(func.count(EvaluationRecord.id)).where(
                EvaluationRecord.status == "failed"
            )
        )
        or 0
    )
    passed_runs = (
        db.scalar(
            select(func.count(EvaluationRecord.id)).where(
                EvaluationRecord.passed.is_(True)
            )
        )
        or 0
    )

    pass_rate = (
        round((passed_runs / total_runs) * 100.0, 2) if total_runs > 0 else None
    )
    avg_faith = db.scalar(select(func.avg(EvaluationRecord.faithfulness_score)))
    avg_rel = db.scalar(select(func.avg(EvaluationRecord.answer_relevance_score)))
    avg_hall = db.scalar(select(func.avg(EvaluationRecord.hallucination_score)))
    avg_dur = db.scalar(select(func.avg(EvaluationRecord.duration_ms)))

    engine_ready = settings.is_gemini_configured
    judge_model = settings.gemini_model.strip() or "gemini-3.5-flash-lite"

    return EvaluationSummaryResponse(
        total_runs=total_runs,
        completed_runs=completed_runs,
        failed_runs=failed_runs,
        passed_runs=passed_runs,
        pass_rate=pass_rate,
        avg_faithfulness=round(float(avg_faith), 4) if avg_faith is not None else None,
        avg_answer_relevance=round(float(avg_rel), 4) if avg_rel is not None else None,
        avg_hallucination_rate=round(float(avg_hall), 4) if avg_hall is not None else None,
        avg_duration_ms=round(float(avg_dur), 2) if avg_dur is not None else None,
        engine_ready=engine_ready,
        engine_name="DeepEval",
        judge_model=judge_model,
        engine_detail=(
            f"DeepEval active with Gemini judge ({judge_model})."
            if engine_ready
            else "GEMINI_API_KEY not configured in backend/.env."
        ),
    )


def get_benchmark_cases() -> List[BenchmarkCaseOut]:
    return [BenchmarkCaseOut(**case) for case in BENCHMARK_TEST_CASES]


def run_benchmark_suite(
    db: Session, payload: BenchmarkRunRequest
) -> BenchmarkRunResponse:
    selected_cases = BENCHMARK_TEST_CASES
    if payload.case_ids:
        id_set = set(payload.case_ids)
        selected_cases = [c for c in BENCHMARK_TEST_CASES if c["case_id"] in id_set]
        if not selected_cases:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No matching benchmark case_ids were found.",
            )

    benchmark_run_id = str(uuid.uuid4())
    suite_start = time.perf_counter()
    results: List[EvaluationRecordOut] = []

    for case in selected_cases:
        req = EvaluateRequest(
            run_name=f"Benchmark: {case['name']}",
            category=case["category"],
            input_prompt=case["input_prompt"],
            actual_output=case["actual_output"],
            retrieval_context=case["retrieval_context"],
            expected_output=case.get("expected_output"),
            faithfulness_threshold=payload.faithfulness_threshold,
            relevance_threshold=payload.relevance_threshold,
            hallucination_threshold=payload.hallucination_threshold,
        )
        res = run_evaluation(
            db, req, benchmark_run_id=benchmark_run_id, is_benchmark=True
        )
        results.append(res)

    duration_ms = round((time.perf_counter() - suite_start) * 1000.0, 2)
    total_cases = len(results)
    passed_cases = sum(1 for r in results if r.passed)
    failed_cases = total_cases - passed_cases
    pass_rate = round((passed_cases / total_cases) * 100.0, 2) if total_cases else 0.0

    faith_vals = [r.faithfulness_score for r in results if r.faithfulness_score is not None]
    rel_vals = [
        r.answer_relevance_score for r in results if r.answer_relevance_score is not None
    ]
    hall_vals = [r.hallucination_score for r in results if r.hallucination_score is not None]

    return BenchmarkRunResponse(
        benchmark_run_id=benchmark_run_id,
        created_at=datetime.now(timezone.utc),
        judge_model=results[0].judge_model if results else settings.gemini_model,
        total_cases=total_cases,
        passed_cases=passed_cases,
        failed_cases=failed_cases,
        pass_rate=pass_rate,
        avg_faithfulness=round(sum(faith_vals) / len(faith_vals), 4) if faith_vals else None,
        avg_answer_relevance=round(sum(rel_vals) / len(rel_vals), 4) if rel_vals else None,
        avg_hallucination_rate=round(sum(hall_vals) / len(hall_vals), 4) if hall_vals else None,
        duration_ms=duration_ms,
        results=results,
    )


def get_benchmark_history(db: Session, limit: int = 20) -> BenchmarkHistoryResponse:
    rows = db.scalars(
        select(EvaluationRecord)
        .where(
            EvaluationRecord.is_benchmark.is_(True),
            EvaluationRecord.benchmark_run_id.is_not(None),
        )
        .order_by(desc(EvaluationRecord.created_at))
    ).all()

    grouped: Dict[str, List[EvaluationRecord]] = {}
    for row in rows:
        if row.benchmark_run_id:
            grouped.setdefault(row.benchmark_run_id, []).append(row)

    items: List[BenchmarkHistoryItem] = []
    for run_id, group in list(grouped.items())[:limit]:
        total_cases = len(group)
        passed_cases = sum(1 for r in group if r.passed)
        failed_cases = total_cases - passed_cases
        faith_vals = [r.faithfulness_score for r in group if r.faithfulness_score is not None]
        rel_vals = [
            r.answer_relevance_score for r in group if r.answer_relevance_score is not None
        ]
        hall_vals = [r.hallucination_score for r in group if r.hallucination_score is not None]

        items.append(
            BenchmarkHistoryItem(
                benchmark_run_id=run_id,
                created_at=group[0].created_at,
                judge_model=group[0].judge_model,
                total_cases=total_cases,
                passed_cases=passed_cases,
                failed_cases=failed_cases,
                pass_rate=round((passed_cases / total_cases) * 100.0, 2),
                avg_faithfulness=round(sum(faith_vals) / len(faith_vals), 4) if faith_vals else None,
                avg_answer_relevance=round(sum(rel_vals) / len(rel_vals), 4) if rel_vals else None,
                avg_hallucination_rate=round(sum(hall_vals) / len(hall_vals), 4) if hall_vals else None,
            )
        )

    return BenchmarkHistoryResponse(total=len(grouped), items=items)
