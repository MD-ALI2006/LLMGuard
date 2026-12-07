from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EvaluateRequest(BaseModel):
    run_name: str = Field(default="Individual Evaluation", min_length=1, max_length=200)
    category: str = Field(default="general", min_length=1, max_length=64)
    input_prompt: str = Field(..., min_length=1, max_length=16000)
    actual_output: str = Field(..., min_length=1, max_length=16000)
    retrieval_context: str = Field(..., min_length=1, max_length=24000)
    expected_output: Optional[str] = Field(default=None, max_length=16000)
    interaction_id: Optional[str] = None
    faithfulness_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    relevance_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    hallucination_threshold: float = Field(default=0.3, ge=0.0, le=1.0)

    @field_validator("input_prompt", "actual_output", "retrieval_context")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Field cannot be empty or whitespace only.")
        return value.strip()


class EvaluationRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    interaction_id: Optional[str] = None
    benchmark_run_id: Optional[str] = None
    is_benchmark: bool = False
    category: str = "general"
    created_at: datetime
    run_name: str
    judge_model: str
    input_prompt: str
    actual_output: str
    retrieval_context: Optional[str] = None
    expected_output: Optional[str] = None
    faithfulness_score: Optional[float] = None
    faithfulness_reason: Optional[str] = None
    answer_relevance_score: Optional[float] = None
    answer_relevance_reason: Optional[str] = None
    hallucination_score: Optional[float] = None
    factual_agreement_score: Optional[float] = None
    hallucination_reason: Optional[str] = None
    factual_grounding_status: Optional[str] = None
    metric_status: Dict[str, str] = Field(default_factory=dict)
    passed: bool
    status: str
    duration_ms: float
    trace_id: Optional[str] = None
    error_message: Optional[str] = None


class EvaluationHistoryResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: List[EvaluationRecordOut]


class EvaluationSummaryResponse(BaseModel):
    total_runs: int
    completed_runs: int
    failed_runs: int
    passed_runs: int
    pass_rate: Optional[float] = None
    avg_faithfulness: Optional[float] = None
    avg_answer_relevance: Optional[float] = None
    avg_hallucination_rate: Optional[float] = None
    avg_duration_ms: Optional[float] = None
    engine_ready: bool = False
    engine_name: str = "DeepEval"
    judge_model: str = "gemini-3.5-flash-lite"
    engine_detail: str = ""


class BenchmarkCaseOut(BaseModel):
    case_id: str
    name: str
    category: str
    expect_pass: bool
    input_prompt: str
    actual_output: str
    retrieval_context: str
    expected_output: Optional[str] = None


class BenchmarkRunRequest(BaseModel):
    case_ids: Optional[List[str]] = None
    faithfulness_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    relevance_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    hallucination_threshold: float = Field(default=0.3, ge=0.0, le=1.0)


class BenchmarkRunResponse(BaseModel):
    benchmark_run_id: str
    created_at: datetime
    judge_model: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    avg_faithfulness: Optional[float] = None
    avg_answer_relevance: Optional[float] = None
    avg_hallucination_rate: Optional[float] = None
    duration_ms: float
    results: List[EvaluationRecordOut]


class BenchmarkHistoryItem(BaseModel):
    benchmark_run_id: str
    created_at: datetime
    judge_model: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    avg_faithfulness: Optional[float] = None
    avg_answer_relevance: Optional[float] = None
    avg_hallucination_rate: Optional[float] = None


class BenchmarkHistoryResponse(BaseModel):
    total: int
    items: List[BenchmarkHistoryItem]
