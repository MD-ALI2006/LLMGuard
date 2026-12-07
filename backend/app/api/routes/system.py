from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import HealthResponse
from app.schemas.system import SystemMetricsResponse, SystemSummaryResponse
from app.services import system_service

router = APIRouter(tags=["System"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health Check",
    description="Returns API health, SQLite connectivity, and readiness status of AI subsystems.",
)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    return system_service.get_health(db)


@router.get(
    "/system/summary",
    response_model=SystemSummaryResponse,
    summary="System Summary",
    description="Returns database record counts, subsystem readiness flags, and persisted settings.",
)
def system_summary(db: Session = Depends(get_db)) -> SystemSummaryResponse:
    return system_service.get_system_summary(db)


@router.get(
    "/system/metrics",
    response_model=SystemMetricsResponse,
    summary="System Metrics",
    description="Computes real aggregated latency, token usage, guardrail block rate, and evaluation scores from SQLite.",
)
def system_metrics(db: Session = Depends(get_db)) -> SystemMetricsResponse:
    return system_service.get_system_metrics(db)
