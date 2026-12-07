from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.observability import (
    ObservabilityHealthResponse,
    ObservabilitySummaryResponse,
    ObservabilityTracesResponse,
)
from app.services import observability_service

router = APIRouter(prefix="/observability", tags=["Observability"])


@router.get(
    "/summary",
    response_model=ObservabilitySummaryResponse,
    summary="Get Observability Summary",
    description="Computes latency trends, token consumption distribution, and Langfuse sync counts from persisted traces.",
)
def observability_summary(db: Session = Depends(get_db)) -> ObservabilitySummaryResponse:
    return observability_service.get_observability_summary(db)


@router.get(
    "/traces",
    response_model=ObservabilityTracesResponse,
    summary="Get Observability Traces",
    description="Lists persisted execution traces with filters for status, operation, sync status, and search.",
)
def observability_traces(
    status: Optional[str] = Query(
        default=None, pattern="^(all|success|blocked|error|sanitized)$"
    ),
    operation: Optional[str] = Query(default=None),
    sync_status: Optional[str] = Query(
        default=None, pattern="^(all|synced|local_only|sync_failed)$"
    ),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ObservabilityTracesResponse:
    return observability_service.get_observability_traces(
        db,
        status_filter=status,
        operation_filter=operation,
        sync_status_filter=sync_status,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/health",
    response_model=ObservabilityHealthResponse,
    summary="Get Observability Health",
    description="Verifies Langfuse Cloud authentication via auth_check() and returns true connectivity status.",
)
def observability_health(
    verify: bool = Query(default=False, description="Force fresh Langfuse auth_check()")
) -> ObservabilityHealthResponse:
    return observability_service.get_observability_health(force=verify)
