import json
from typing import List, Optional
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import ObservabilityTrace
from app.schemas.observability import (
    LatencyTrendPoint,
    ModelTokenBreakdown,
    ObservabilityHealthResponse,
    ObservabilitySummaryResponse,
    ObservabilityTraceOut,
    ObservabilityTracesResponse,
)
from app.services import langfuse_service


def _to_trace_out(row: ObservabilityTrace) -> ObservabilityTraceOut:
    try:
        metadata = json.loads(row.metadata_json or "{}")
        if not isinstance(metadata, dict):
            metadata = {}
    except json.JSONDecodeError:
        metadata = {}

    return ObservabilityTraceOut(
        id=row.id,
        interaction_id=row.interaction_id,
        trace_id=row.trace_id,
        created_at=row.created_at,
        operation=row.operation or "chat",
        trace_name=row.trace_name,
        model_name=row.model_name,
        status=row.status,
        input_guardrail_ms=row.input_guardrail_ms,
        llm_latency_ms=row.llm_latency_ms,
        output_guardrail_ms=row.output_guardrail_ms,
        total_latency_ms=row.total_latency_ms,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        total_tokens=row.total_tokens,
        langfuse_url=row.langfuse_url,
        langfuse_synced=row.langfuse_synced,
        sync_status=row.sync_status or ("synced" if row.langfuse_synced else "local_only"),
        sync_error=row.sync_error,
        metadata=metadata,
    )


def get_observability_summary(db: Session) -> ObservabilitySummaryResponse:
    total_traces = db.scalar(select(func.count(ObservabilityTrace.id))) or 0
    success_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.status == "success"
            )
        )
        or 0
    )
    blocked_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.status == "blocked"
            )
        )
        or 0
    )
    error_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.status == "error"
            )
        )
        or 0
    )
    sanitized_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.status == "sanitized"
            )
        )
        or 0
    )
    synced_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.langfuse_synced.is_(True)
            )
        )
        or 0
    )
    local_only_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.sync_status == "local_only"
            )
        )
        or 0
    )
    sync_failed_traces = (
        db.scalar(
            select(func.count(ObservabilityTrace.id)).where(
                ObservabilityTrace.sync_status == "sync_failed"
            )
        )
        or 0
    )

    error_and_block_rate = (
        round(((blocked_traces + error_traces) / total_traces) * 100.0, 2)
        if total_traces > 0
        else None
    )

    avg_total_latency = db.scalar(select(func.avg(ObservabilityTrace.total_latency_ms)))
    avg_llm_latency = db.scalar(select(func.avg(ObservabilityTrace.llm_latency_ms)))
    prompt_tokens = (
        db.scalar(
            select(func.coalesce(func.sum(ObservabilityTrace.prompt_tokens), 0))
        )
        or 0
    )
    completion_tokens = (
        db.scalar(
            select(func.coalesce(func.sum(ObservabilityTrace.completion_tokens), 0))
        )
        or 0
    )
    total_tokens = (
        db.scalar(
            select(func.coalesce(func.sum(ObservabilityTrace.total_tokens), 0))
        )
        or 0
    )

    # Recent latency trend points (chronological order for charts)
    recent_rows = list(
        reversed(
            db.scalars(
                select(ObservabilityTrace)
                .order_by(desc(ObservabilityTrace.created_at))
                .limit(20)
            ).all()
        )
    )
    latency_trends: List[LatencyTrendPoint] = [
        LatencyTrendPoint(
            trace_id=r.trace_id,
            timestamp=r.created_at,
            operation=r.operation or "chat",
            status=r.status,
            total_latency_ms=round(float(r.total_latency_ms), 2),
            llm_latency_ms=round(float(r.llm_latency_ms), 2),
            guardrail_ms=round(float(r.input_guardrail_ms + r.output_guardrail_ms), 2),
        )
        for r in recent_rows
    ]

    # Token distribution grouped by model
    token_rows = db.execute(
        select(
            ObservabilityTrace.model_name,
            func.coalesce(func.sum(ObservabilityTrace.prompt_tokens), 0),
            func.coalesce(func.sum(ObservabilityTrace.completion_tokens), 0),
            func.coalesce(func.sum(ObservabilityTrace.total_tokens), 0),
            func.count(ObservabilityTrace.id),
        )
        .group_by(ObservabilityTrace.model_name)
        .order_by(desc(func.sum(ObservabilityTrace.total_tokens)))
    ).all()

    token_distribution: List[ModelTokenBreakdown] = [
        ModelTokenBreakdown(
            model_name=str(model),
            prompt_tokens=int(p_tok),
            completion_tokens=int(c_tok),
            total_tokens=int(t_tok),
            trace_count=int(cnt),
        )
        for model, p_tok, c_tok, t_tok, cnt in token_rows
    ]

    return ObservabilitySummaryResponse(
        total_traces=total_traces,
        success_traces=success_traces,
        blocked_traces=blocked_traces,
        error_traces=error_traces,
        sanitized_traces=sanitized_traces,
        langfuse_synced_traces=synced_traces,
        local_only_traces=local_only_traces,
        sync_failed_traces=sync_failed_traces,
        error_and_block_rate=error_and_block_rate,
        avg_total_latency_ms=(
            round(float(avg_total_latency), 2)
            if avg_total_latency is not None
            else None
        ),
        avg_llm_latency_ms=(
            round(float(avg_llm_latency), 2) if avg_llm_latency is not None else None
        ),
        total_prompt_tokens=int(prompt_tokens),
        total_completion_tokens=int(completion_tokens),
        total_tokens=int(total_tokens),
        latency_trends=latency_trends,
        token_distribution=token_distribution,
    )


def get_observability_traces(
    db: Session,
    status_filter: Optional[str] = None,
    operation_filter: Optional[str] = None,
    sync_status_filter: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> ObservabilityTracesResponse:
    base_query = select(ObservabilityTrace)
    count_query = select(func.count(ObservabilityTrace.id))

    if status_filter and status_filter != "all":
        base_query = base_query.where(ObservabilityTrace.status == status_filter)
        count_query = count_query.where(ObservabilityTrace.status == status_filter)

    if operation_filter and operation_filter != "all":
        base_query = base_query.where(ObservabilityTrace.operation == operation_filter)
        count_query = count_query.where(ObservabilityTrace.operation == operation_filter)

    if sync_status_filter and sync_status_filter != "all":
        base_query = base_query.where(
            ObservabilityTrace.sync_status == sync_status_filter
        )
        count_query = count_query.where(
            ObservabilityTrace.sync_status == sync_status_filter
        )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = or_(
            ObservabilityTrace.trace_id.ilike(pattern),
            ObservabilityTrace.trace_name.ilike(pattern),
            ObservabilityTrace.model_name.ilike(pattern),
            ObservabilityTrace.operation.ilike(pattern),
        )
        base_query = base_query.where(cond)
        count_query = count_query.where(cond)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        base_query.order_by(desc(ObservabilityTrace.created_at))
        .offset(offset)
        .limit(limit)
    ).all()

    return ObservabilityTracesResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_trace_out(row) for row in rows],
    )


def get_observability_health(force: bool = False) -> ObservabilityHealthResponse:
    conn = langfuse_service.verify_langfuse_connection(force=force)
    return ObservabilityHealthResponse(
        langfuse_configured=conn.configured,
        langfuse_verified=conn.verified,
        langfuse_base_url=conn.base_url,
        status=conn.status,
        detail=conn.detail,
    )
