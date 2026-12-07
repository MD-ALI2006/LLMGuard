from datetime import datetime
from typing import List
from pydantic import BaseModel

from app.schemas.chat import LLMInteractionOut
from app.schemas.evaluation import EvaluationRecordOut, EvaluationSummaryResponse
from app.schemas.guardrails import GuardrailRecordOut, GuardrailSummaryResponse
from app.schemas.observability import (
    ObservabilityHealthResponse,
    ObservabilitySummaryResponse,
    ObservabilityTraceOut,
)
from app.schemas.system import SystemMetricsResponse, SystemSummaryResponse


class SystemReportResponse(BaseModel):
    report_type: str = "system"
    platform_version: str
    generated_at: datetime
    summary: SystemSummaryResponse
    metrics: SystemMetricsResponse
    evaluation_summary: EvaluationSummaryResponse
    guardrails_summary: GuardrailSummaryResponse
    observability_summary: ObservabilitySummaryResponse
    recent_interactions: List[LLMInteractionOut]


class EvaluationReportResponse(BaseModel):
    report_type: str = "evaluation"
    platform_version: str
    generated_at: datetime
    summary: EvaluationSummaryResponse
    records: List[EvaluationRecordOut]


class SafetyReportResponse(BaseModel):
    report_type: str = "safety"
    platform_version: str
    generated_at: datetime
    summary: GuardrailSummaryResponse
    recent_incidents: List[GuardrailRecordOut]
    records: List[GuardrailRecordOut]


class ObservabilityReportResponse(BaseModel):
    report_type: str = "observability"
    platform_version: str
    generated_at: datetime
    summary: ObservabilitySummaryResponse
    langfuse_health: ObservabilityHealthResponse
    local_telemetry_status: str
    traces: List[ObservabilityTraceOut]
