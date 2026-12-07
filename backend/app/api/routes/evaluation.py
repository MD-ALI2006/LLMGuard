from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ErrorResponse
from app.schemas.evaluation import (
    BenchmarkCaseOut,
    BenchmarkHistoryResponse,
    BenchmarkRunRequest,
    BenchmarkRunResponse,
    EvaluateRequest,
    EvaluationHistoryResponse,
    EvaluationRecordOut,
    EvaluationSummaryResponse,
)
from app.services import evaluation_service

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])


@router.post(
    "/evaluate",
    response_model=EvaluationRecordOut,
    responses={
        503: {
            "model": ErrorResponse,
            "description": "DeepEval judge requires GEMINI_API_KEY in backend/.env.",
        }
    },
    summary="Run LLM Evaluation",
    description="Evaluates Faithfulness, Answer Relevance, and Hallucination Rate with DeepEval and saves results in SQLite.",
)
def evaluate_llm_output(
    payload: EvaluateRequest, db: Session = Depends(get_db)
) -> EvaluationRecordOut:
    return evaluation_service.run_evaluation(db, payload)


@router.get(
    "/history",
    response_model=EvaluationHistoryResponse,
    summary="Get Evaluation History",
    description="Lists persisted DeepEval evaluation records with optional search and category filters.",
)
def evaluation_history(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> EvaluationHistoryResponse:
    return evaluation_service.get_evaluation_history(
        db, search=search, category=category, limit=limit, offset=offset
    )


@router.get(
    "/summary",
    response_model=EvaluationSummaryResponse,
    summary="Get Evaluation Summary",
    description="Computes aggregate DeepEval pass rate, average metric scores, and engine readiness from SQLite.",
)
def evaluation_summary(db: Session = Depends(get_db)) -> EvaluationSummaryResponse:
    return evaluation_service.get_evaluation_summary(db)


@router.get(
    "/benchmarks/cases",
    response_model=List[BenchmarkCaseOut],
    summary="List Benchmark Suite Cases",
    description="Returns the built-in multi-category DeepEval benchmark test cases.",
)
def list_benchmark_cases() -> List[BenchmarkCaseOut]:
    return evaluation_service.get_benchmark_cases()


@router.post(
    "/benchmarks/run",
    response_model=BenchmarkRunResponse,
    responses={
        503: {
            "model": ErrorResponse,
            "description": "DeepEval judge requires GEMINI_API_KEY in backend/.env.",
        }
    },
    summary="Run Benchmark Suite",
    description="Executes the DeepEval benchmark suite across categories and stores results in SQLite.",
)
def run_benchmark_suite(
    payload: BenchmarkRunRequest, db: Session = Depends(get_db)
) -> BenchmarkRunResponse:
    return evaluation_service.run_benchmark_suite(db, payload)


@router.get(
    "/benchmarks/history",
    response_model=BenchmarkHistoryResponse,
    summary="Get Benchmark Run History",
    description="Returns past benchmark suite executions grouped with real pass/fail statistics.",
)
def benchmark_history(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> BenchmarkHistoryResponse:
    return evaluation_service.get_benchmark_history(db, limit=limit)
