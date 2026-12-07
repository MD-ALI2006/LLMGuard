from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict


class AppSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: str
    description: Optional[str] = None
    updated_at: datetime


class SystemSummaryResponse(BaseModel):
    total_interactions: int
    total_evaluations: int
    total_guardrail_checks: int
    total_traces: int
    database_connected: bool
    subsystems_ready: Dict[str, bool]
    settings: List[AppSettingOut]


class SystemMetricsResponse(BaseModel):
    total_requests: int
    completed_requests: int
    blocked_requests: int
    error_requests: int
    avg_latency_ms: Optional[float] = None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    guardrail_block_rate: Optional[float] = None
    avg_faithfulness: Optional[float] = None
    avg_answer_relevance: Optional[float] = None
    avg_hallucination_rate: Optional[float] = None
