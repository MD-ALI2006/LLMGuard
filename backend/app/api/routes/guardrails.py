from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.guardrails import (
    GuardrailCheckRequest,
    GuardrailHistoryResponse,
    GuardrailRecordOut,
    GuardrailSummaryResponse,
)
from app.services import guardrails_service

router = APIRouter(prefix="/guardrails", tags=["Guardrails"])


@router.post(
    "/check-input",
    response_model=GuardrailRecordOut,
    summary="Check Input Guardrails",
    description="Validates user input against Guardrails AI prompt injection, jailbreak, toxicity, harmful threat, and PII/credential redaction validators.",
)
def check_input_guardrails(
    payload: GuardrailCheckRequest, db: Session = Depends(get_db)
) -> GuardrailRecordOut:
    return guardrails_service.check_input(db, payload)


@router.post(
    "/check-output",
    response_model=GuardrailRecordOut,
    summary="Check Output Guardrails",
    description="Validates AI output against Guardrails AI toxicity, harmful threat, and PII/credential redaction validators.",
)
def check_output_guardrails(
    payload: GuardrailCheckRequest, db: Session = Depends(get_db)
) -> GuardrailRecordOut:
    return guardrails_service.check_output(db, payload)


@router.get(
    "/history",
    response_model=GuardrailHistoryResponse,
    summary="Get Guardrails History",
    description="Lists persisted guardrail inspection records with filters for action, direction, threat category, date, and search text.",
)
def guardrails_history(
    direction: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    threat_category: Optional[str] = Query(default=None),
    date: Optional[str] = Query(default=None, description="Filter UTC date (YYYY-MM-DD)"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> GuardrailHistoryResponse:
    return guardrails_service.get_guardrails_history(
        db,
        direction=direction,
        action=action,
        threat_category=threat_category,
        date_str=date,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/summary",
    response_model=GuardrailSummaryResponse,
    summary="Get Guardrails Summary",
    description="Computes real safety overview counts, action breakdown, and threat classification summary from SQLite.",
)
def guardrails_summary(db: Session = Depends(get_db)) -> GuardrailSummaryResponse:
    return guardrails_service.get_guardrails_summary(db)
