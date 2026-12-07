import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class LLMInteraction(Base):
    __tablename__ = "llm_interactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    system_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    sanitized_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", index=True)
    input_guardrail_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    output_guardrail_passed: Mapped[bool] = mapped_column(Boolean, default=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluations = relationship("EvaluationRecord", back_populates="interaction")
    guardrails = relationship("GuardrailRecord", back_populates="interaction")
    traces = relationship("ObservabilityTrace", back_populates="interaction")


class EvaluationRecord(Base):
    __tablename__ = "evaluation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    interaction_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("llm_interactions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    benchmark_run_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True, index=True
    )
    is_benchmark: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    category: Mapped[str] = mapped_column(String(64), default="general", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    run_name: Mapped[str] = mapped_column(String(200), nullable=False)
    judge_model: Mapped[str] = mapped_column(String(100), nullable=False)
    input_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    actual_output: Mapped[str] = mapped_column(Text, nullable=False)
    retrieval_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    faithfulness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    faithfulness_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    answer_relevance_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_relevance_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    hallucination_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    hallucination_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    factual_grounding_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metric_status_json: Mapped[str] = mapped_column(Text, default="{}")
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", index=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    interaction = relationship("LLMInteraction", back_populates="evaluations")


class GuardrailRecord(Base):
    __tablename__ = "guardrail_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    interaction_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("llm_interactions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    direction: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    input_text: Mapped[str] = mapped_column(Text, nullable=False)
    sanitized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    passed: Mapped[bool] = mapped_column(Boolean, default=True)
    action_taken: Mapped[str] = mapped_column(String(32), default="allow", index=True)
    risk_category: Mapped[str] = mapped_column(String(64), default="none", index=True)
    severity: Mapped[str] = mapped_column(String(16), default="low", index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    matched_validators_json: Mapped[str] = mapped_column(Text, default="[]")
    redaction_categories_json: Mapped[str] = mapped_column(Text, default="[]")
    violations_json: Mapped[str] = mapped_column(Text, default="[]")
    pii_redacted_count: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)

    interaction = relationship("LLMInteraction", back_populates="guardrails")


class ObservabilityTrace(Base):
    __tablename__ = "observability_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    interaction_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("llm_interactions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    trace_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, index=True
    )
    operation: Mapped[str] = mapped_column(String(64), default="chat", index=True)
    trace_name: Mapped[str] = mapped_column(String(200), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", index=True)
    input_guardrail_ms: Mapped[float] = mapped_column(Float, default=0.0)
    llm_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    output_guardrail_ms: Mapped[float] = mapped_column(Float, default=0.0)
    total_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    langfuse_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    langfuse_synced: Mapped[bool] = mapped_column(Boolean, default=False)
    sync_status: Mapped[str] = mapped_column(String(32), default="local_only", index=True)
    sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    interaction = relationship("LLMInteraction", back_populates="traces")


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
