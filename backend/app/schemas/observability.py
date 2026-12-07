from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class LatencyTrendPoint(BaseModel):
    trace_id: str
    timestamp: datetime
    operation: str
    status: str
    total_latency_ms: float
    llm_latency_ms: float
    guardrail_ms: float


class ModelTokenBreakdown(BaseModel):
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    trace_count: int


class ObservabilityTraceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    interaction_id: Optional[str] = None
    trace_id: str
    created_at: datetime
    operation: str = "chat"
    trace_name: str
    model_name: str
    status: str
    input_guardrail_ms: float
    llm_latency_ms: float
    output_guardrail_ms: float
    total_latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    langfuse_url: Optional[str] = None
    langfuse_synced: bool
    sync_status: str = "local_only"
    sync_error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ObservabilityTracesResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[ObservabilityTraceOut]


class ObservabilitySummaryResponse(BaseModel):
    total_traces: int
    success_traces: int
    blocked_traces: int
    error_traces: int
    sanitized_traces: int = 0
    langfuse_synced_traces: int
    local_only_traces: int = 0
    sync_failed_traces: int = 0
    error_and_block_rate: Optional[float] = None
    avg_total_latency_ms: Optional[float] = None
    avg_llm_latency_ms: Optional[float] = None
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    latency_trends: List[LatencyTrendPoint] = Field(default_factory=list)
    token_distribution: List[ModelTokenBreakdown] = Field(default_factory=list)


class ObservabilityHealthResponse(BaseModel):
    langfuse_configured: bool
    langfuse_verified: bool = False
    langfuse_base_url: str
    status: str
    detail: str
