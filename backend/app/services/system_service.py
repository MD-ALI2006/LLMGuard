from datetime import datetime, timezone
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AppSetting,
    EvaluationRecord,
    GuardrailRecord,
    LLMInteraction,
    ObservabilityTrace,
)
from app.schemas.common import HealthResponse, SubsystemStatus
from app.schemas.system import (
    AppSettingOut,
    SystemMetricsResponse,
    SystemSummaryResponse,
)
from app.services import langfuse_service


def check_database_connected(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_subsystems_status(db: Session) -> dict[str, SubsystemStatus]:
    db_ok = check_database_connected(db)
    gemini_cfg = settings.is_gemini_configured
    langfuse_cfg = settings.is_langfuse_configured

    return {
        "sqlite": SubsystemStatus(
            name="SQLite Database",
            configured=True,
            ready=db_ok,
            status="connected" if db_ok else "error",
            detail="SQLite persistence active" if db_ok else "Database connectivity failed",
        ),
        "gemini": SubsystemStatus(
            name="Google Gemini API",
            configured=gemini_cfg,
            ready=gemini_cfg,
            status="connected" if gemini_cfg else "awaiting_api_key",
            detail=(
                f"Gemini SDK ready (model: {settings.gemini_model})."
                if gemini_cfg
                else "GEMINI_API_KEY not set in backend/.env."
            ),
        ),
        "deepeval": SubsystemStatus(
            name="DeepEval Engine",
            configured=gemini_cfg,
            ready=gemini_cfg,
            status="connected" if gemini_cfg else "awaiting_api_key",
            detail=(
                f"DeepEval ready with Gemini judge ({settings.gemini_model})."
                if gemini_cfg
                else "GEMINI_API_KEY required for DeepEval Gemini judge."
            ),
        ),
        "guardrails": SubsystemStatus(
            name="Guardrails AI",
            configured=True,
            ready=True,
            status="connected",
            detail="Guardrails AI bidirectional input/output validators active.",
        ),
        "langfuse": (
            lambda lf: SubsystemStatus(
                name="Langfuse Cloud",
                configured=lf.configured,
                ready=lf.verified,
                status=lf.status,
                detail=lf.detail,
            )
        )(langfuse_service.verify_langfuse_connection()),
    }


def get_health(db: Session) -> HealthResponse:
    subsystems = get_subsystems_status(db)
    db_ok = subsystems["sqlite"].ready
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        app_version=settings.app_version,
        environment=settings.environment,
        database="connected" if db_ok else "disconnected",
        timestamp=datetime.now(timezone.utc),
        subsystems=subsystems,
    )


def get_system_summary(db: Session) -> SystemSummaryResponse:
    db_ok = check_database_connected(db)
    subsystems = get_subsystems_status(db)

    total_interactions = db.scalar(select(func.count(LLMInteraction.id))) or 0
    total_evaluations = db.scalar(select(func.count(EvaluationRecord.id))) or 0
    total_guardrail_checks = db.scalar(select(func.count(GuardrailRecord.id))) or 0
    total_traces = db.scalar(select(func.count(ObservabilityTrace.id))) or 0

    settings_rows = db.scalars(select(AppSetting).order_by(AppSetting.key)).all()

    return SystemSummaryResponse(
        total_interactions=total_interactions,
        total_evaluations=total_evaluations,
        total_guardrail_checks=total_guardrail_checks,
        total_traces=total_traces,
        database_connected=db_ok,
        subsystems_ready={key: val.ready for key, val in subsystems.items()},
        settings=[AppSettingOut.model_validate(row) for row in settings_rows],
    )


def get_system_metrics(db: Session) -> SystemMetricsResponse:
    total_requests = db.scalar(select(func.count(LLMInteraction.id))) or 0
    completed_requests = (
        db.scalar(
            select(func.count(LLMInteraction.id)).where(
                LLMInteraction.status == "completed"
            )
        )
        or 0
    )
    blocked_requests = (
        db.scalar(
            select(func.count(LLMInteraction.id)).where(
                LLMInteraction.status.in_(["blocked_input", "blocked_output"])
            )
        )
        or 0
    )
    error_requests = (
        db.scalar(
            select(func.count(LLMInteraction.id)).where(LLMInteraction.status == "error")
        )
        or 0
    )

    avg_latency = db.scalar(select(func.avg(LLMInteraction.latency_ms)))
    prompt_tokens = (
        db.scalar(select(func.coalesce(func.sum(LLMInteraction.prompt_tokens), 0))) or 0
    )
    completion_tokens = (
        db.scalar(select(func.coalesce(func.sum(LLMInteraction.completion_tokens), 0)))
        or 0
    )
    total_tokens = (
        db.scalar(select(func.coalesce(func.sum(LLMInteraction.total_tokens), 0))) or 0
    )

    total_guardrails = db.scalar(select(func.count(GuardrailRecord.id))) or 0
    blocked_guardrails = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.action_taken == "block"
            )
        )
        or 0
    )
    block_rate = (
        round((blocked_guardrails / total_guardrails) * 100.0, 2)
        if total_guardrails > 0
        else None
    )

    avg_faith = db.scalar(select(func.avg(EvaluationRecord.faithfulness_score)))
    avg_rel = db.scalar(select(func.avg(EvaluationRecord.answer_relevance_score)))
    avg_hall = db.scalar(select(func.avg(EvaluationRecord.hallucination_score)))

    return SystemMetricsResponse(
        total_requests=total_requests,
        completed_requests=completed_requests,
        blocked_requests=blocked_requests,
        error_requests=error_requests,
        avg_latency_ms=round(float(avg_latency), 2) if avg_latency is not None else None,
        prompt_tokens=int(prompt_tokens),
        completion_tokens=int(completion_tokens),
        total_tokens=int(total_tokens),
        guardrail_block_rate=block_rate,
        avg_faithfulness=round(float(avg_faith), 4) if avg_faith is not None else None,
        avg_answer_relevance=round(float(avg_rel), 4) if avg_rel is not None else None,
        avg_hallucination_rate=round(float(avg_hall), 4) if avg_hall is not None else None,
    )
