from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class GuardrailCheckRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=24000)
    interaction_id: Optional[str] = None
    detect_prompt_injection: bool = True
    detect_jailbreak: bool = True
    detect_toxicity: bool = True
    detect_harmful_threat: bool = True
    redact_pii: bool = True

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Input text cannot be empty or whitespace only.")
        return value.strip()


class GuardrailRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    interaction_id: Optional[str] = None
    created_at: datetime
    direction: str
    input_text: str
    sanitized_text: Optional[str] = None
    passed: bool
    action_taken: str
    verdict: str = "ALLOW"
    risk_category: str = "none"
    severity: str = "low"
    reason: Optional[str] = None
    matched_validators: List[str] = Field(default_factory=list)
    redaction_categories: List[str] = Field(default_factory=list)
    violations: List[Dict[str, Any]] = Field(default_factory=list)
    pii_redacted_count: int
    latency_ms: float


class GuardrailHistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[GuardrailRecordOut]


class GuardrailSummaryResponse(BaseModel):
    total_checks: int
    input_checks: int
    output_checks: int
    passed_checks: int
    accepted_prompts: int
    blocked_prompts: int
    sanitized_outputs: int
    prompt_injections: int
    unsafe_outputs: int
    blocked_checks: int
    redacted_checks: int
    total_pii_redacted: int
    avg_latency_ms: Optional[float] = None
    action_breakdown: Dict[str, int] = Field(default_factory=dict)
    threat_classification: Dict[str, int] = Field(default_factory=dict)
    engine_ready: bool = True
    engine_name: str = "Guardrails AI"
    active_validators: List[str] = Field(default_factory=list)
