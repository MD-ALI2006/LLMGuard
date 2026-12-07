from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatMessageTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=16000)


class ChatRequest(BaseModel):
    prompt: str = Field(
        ..., min_length=1, max_length=16000, description="User prompt text"
    )
    session_id: Optional[str] = Field(
        default=None, max_length=64, description="Conversation session identifier"
    )
    history: List[ChatMessageTurn] = Field(
        default_factory=list,
        description="Prior conversation turns for multi-turn context",
    )
    model: Optional[str] = Field(default=None, description="Target Gemini model name")
    system_prompt: Optional[str] = Field(default=None, max_length=4000)
    context: Optional[str] = Field(default=None, max_length=16000)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, ge=1, le=8192)
    enable_input_guardrails: bool = True
    enable_output_guardrails: bool = True
    redact_pii: bool = True

    @field_validator("prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Prompt cannot be empty or whitespace only.")
        return value.strip()


class LLMInteractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: Optional[str] = None
    created_at: datetime
    model_name: str
    system_prompt: Optional[str] = None
    prompt: str
    sanitized_prompt: Optional[str] = None
    context: Optional[str] = None
    response: Optional[str] = None
    final_response: Optional[str] = None
    status: str
    input_guardrail_passed: bool
    output_guardrail_passed: bool
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    trace_id: Optional[str] = None
    error_message: Optional[str] = None
    guardrail_summary: Optional[Dict[str, Any]] = None


class ChatHistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[LLMInteractionOut]
