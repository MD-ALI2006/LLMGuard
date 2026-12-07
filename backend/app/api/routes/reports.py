from typing import Literal
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.reports import (
    EvaluationReportResponse,
    ObservabilityReportResponse,
    SafetyReportResponse,
    SystemReportResponse,
)
from app.services import reports_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get(
    "/system",
    response_model=SystemReportResponse,
    summary="System Summary Report",
    description="Generates a structured System Summary Report combining real LLM, Evaluation, Guardrails, and Observability metrics.",
)
def system_report(
    limit: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> SystemReportResponse:
    return reports_service.get_system_report(db, limit=limit)


@router.get(
    "/evaluation",
    response_model=EvaluationReportResponse,
    summary="LLM Evaluation Report",
    description="Generates a structured DeepEval report with aggregate scores and recent evaluation cases.",
)
def evaluation_report(
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> EvaluationReportResponse:
    return reports_service.get_evaluation_report(db, limit=limit)


@router.get(
    "/safety",
    response_model=SafetyReportResponse,
    summary="Safety Audit Report",
    description="Generates a structured Guardrails AI safety audit report with threat categories and recent security incidents.",
)
def safety_report(
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> SafetyReportResponse:
    return reports_service.get_safety_report(db, limit=limit)


@router.get(
    "/observability",
    response_model=ObservabilityReportResponse,
    summary="Observability Report",
    description="Generates a structured observability report with latency, token totals, Langfuse sync status, and trace logs.",
)
def observability_report(
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> ObservabilityReportResponse:
    return reports_service.get_observability_report(db, limit=limit)


@router.get(
    "/{report_type}/export",
    summary="Export Report",
    description="Exports any of the four report types in Markdown, JSON, or CSV format from persisted SQLite data.",
)
def export_report(
    report_type: Literal["system", "evaluation", "safety", "observability"],
    format: Literal["markdown", "json", "csv"] = Query(default="markdown"),
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Response:
    content, media_type, filename = reports_service.export_report_content(
        db, report_type=report_type, fmt=format, limit=limit
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
