import json
import uuid
from datetime import datetime, time, timezone
from typing import Dict, Optional
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import GuardrailRecord, ObservabilityTrace
from app.schemas.guardrails import (
    GuardrailCheckRequest,
    GuardrailHistoryResponse,
    GuardrailRecordOut,
    GuardrailSummaryResponse,
)
from app.services import langfuse_service
from app.services.guardrails_engine import run_guardrails_inspection


ACTIVE_VALIDATORS = [
    "llmguard/prompt_injection",
    "llmguard/jailbreak",
    "llmguard/toxicity",
    "llmguard/harmful_threat",
    "llmguard/pii_credential_redactor",
]


def _parse_json_list(raw: Optional[str]) -> list:
    try:
        parsed = json.loads(raw or "[]")
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _action_to_verdict(action_taken: str) -> str:
    if action_taken == "block":
        return "BLOCK"
    if action_taken == "redact":
        return "SANITIZE"
    return "ALLOW"


def _to_guardrail_out(row: GuardrailRecord) -> GuardrailRecordOut:
    return GuardrailRecordOut(
        id=row.id,
        interaction_id=row.interaction_id,
        created_at=row.created_at,
        direction=row.direction,
        input_text=row.input_text,
        sanitized_text=row.sanitized_text,
        passed=row.passed,
        action_taken=row.action_taken,
        verdict=_action_to_verdict(row.action_taken),
        risk_category=row.risk_category or "none",
        severity=row.severity or "low",
        reason=row.reason,
        matched_validators=_parse_json_list(row.matched_validators_json),
        redaction_categories=_parse_json_list(row.redaction_categories_json),
        violations=_parse_json_list(row.violations_json),
        pii_redacted_count=row.pii_redacted_count,
        latency_ms=row.latency_ms,
    )


def _execute_and_persist(
    db: Session,
    payload: GuardrailCheckRequest,
    direction: str,
    commit: bool = True,
) -> GuardrailRecordOut:
    result = run_guardrails_inspection(
        text=payload.text,
        direction=direction,
        detect_prompt_injection=payload.detect_prompt_injection,
        detect_jailbreak=payload.detect_jailbreak,
        detect_toxicity=payload.detect_toxicity,
        detect_harmful_threat=payload.detect_harmful_threat,
        redact_pii=payload.redact_pii,
    )

    record = GuardrailRecord(
        id=str(uuid.uuid4()),
        interaction_id=payload.interaction_id,
        direction=direction,
        input_text=result.input_text,
        sanitized_text=result.sanitized_text,
        passed=result.passed,
        action_taken=result.action_taken,
        risk_category=result.risk_category,
        severity=result.severity,
        reason=result.reason,
        matched_validators_json=json.dumps(result.matched_validators),
        redaction_categories_json=json.dumps(result.redaction_categories),
        violations_json=json.dumps(result.violations),
        pii_redacted_count=result.pii_redacted_count,
        latency_ms=result.latency_ms,
    )
    db.add(record)

    if payload.interaction_id is None:
        trace_status = (
            "blocked"
            if result.action_taken == "block"
            else ("sanitized" if result.action_taken == "redact" else "success")
        )
        gr_meta = {
            "direction": direction,
            "verdict": result.verdict,
            "risk_category": result.risk_category,
            "severity": result.severity,
            "pii_redacted_count": result.pii_redacted_count,
            "matched_validators": result.matched_validators,
        }
        emit_res = langfuse_service.emit_guardrail_trace(
            direction=direction,
            input_preview=result.input_text,
            verdict=result.verdict,
            risk_category=result.risk_category,
            severity=result.severity,
            reason=result.reason,
            latency_ms=result.latency_ms,
            metadata=gr_meta,
        )
        db.add(
            ObservabilityTrace(
                interaction_id=None,
                trace_id=emit_res.trace_id,
                operation=f"guardrail_{direction}",
                trace_name=f"guardrails-{direction}",
                model_name="guardrails-ai",
                status=trace_status,
                input_guardrail_ms=result.latency_ms if direction == "input" else 0.0,
                output_guardrail_ms=result.latency_ms if direction == "output" else 0.0,
                total_latency_ms=result.latency_ms,
                langfuse_url=emit_res.langfuse_url,
                langfuse_synced=emit_res.langfuse_synced,
                sync_status=emit_res.sync_status,
                sync_error=emit_res.sync_error,
                metadata_json=json.dumps(gr_meta),
            )
        )

    if commit:
        db.commit()
        db.refresh(record)
    else:
        db.flush()
    return _to_guardrail_out(record)


def check_input(
    db: Session, payload: GuardrailCheckRequest, commit: bool = True
) -> GuardrailRecordOut:
    return _execute_and_persist(db, payload, direction="input", commit=commit)


def check_output(
    db: Session, payload: GuardrailCheckRequest, commit: bool = True
) -> GuardrailRecordOut:
    return _execute_and_persist(db, payload, direction="output", commit=commit)


def get_guardrails_history(
    db: Session,
    direction: Optional[str] = None,
    action: Optional[str] = None,
    threat_category: Optional[str] = None,
    date_str: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> GuardrailHistoryResponse:
    base_query = select(GuardrailRecord)
    count_query = select(func.count(GuardrailRecord.id))

    if direction and direction != "all":
        base_query = base_query.where(GuardrailRecord.direction == direction)
        count_query = count_query.where(GuardrailRecord.direction == direction)

    if action and action != "all":
        base_query = base_query.where(GuardrailRecord.action_taken == action)
        count_query = count_query.where(GuardrailRecord.action_taken == action)

    if threat_category and threat_category != "all":
        base_query = base_query.where(GuardrailRecord.risk_category == threat_category)
        count_query = count_query.where(GuardrailRecord.risk_category == threat_category)

    if date_str and date_str.strip():
        try:
            target_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
            start_dt = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
            end_dt = datetime.combine(target_date, time.max, tzinfo=timezone.utc)
            base_query = base_query.where(
                GuardrailRecord.created_at >= start_dt,
                GuardrailRecord.created_at <= end_dt,
            )
            count_query = count_query.where(
                GuardrailRecord.created_at >= start_dt,
                GuardrailRecord.created_at <= end_dt,
            )
        except ValueError:
            pass

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        cond = or_(
            GuardrailRecord.input_text.ilike(pattern),
            GuardrailRecord.reason.ilike(pattern),
            GuardrailRecord.risk_category.ilike(pattern),
        )
        base_query = base_query.where(cond)
        count_query = count_query.where(cond)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        base_query.order_by(desc(GuardrailRecord.created_at))
        .offset(offset)
        .limit(limit)
    ).all()

    return GuardrailHistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_guardrail_out(row) for row in rows],
    )


def get_guardrails_summary(db: Session) -> GuardrailSummaryResponse:
    total_checks = db.scalar(select(func.count(GuardrailRecord.id))) or 0
    input_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "input"
            )
        )
        or 0
    )
    output_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "output"
            )
        )
        or 0
    )
    passed_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.passed.is_(True)
            )
        )
        or 0
    )
    accepted_prompts = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "input",
                GuardrailRecord.action_taken == "allow",
            )
        )
        or 0
    )
    blocked_prompts = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "input",
                GuardrailRecord.action_taken == "block",
            )
        )
        or 0
    )
    sanitized_outputs = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "output",
                GuardrailRecord.action_taken == "redact",
            )
        )
        or 0
    )
    prompt_injections = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.risk_category == "prompt_injection"
            )
        )
        or 0
    )
    unsafe_outputs = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.direction == "output",
                GuardrailRecord.action_taken == "block",
            )
        )
        or 0
    )
    blocked_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.action_taken == "block"
            )
        )
        or 0
    )
    redacted_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.action_taken == "redact"
            )
        )
        or 0
    )
    allowed_checks = (
        db.scalar(
            select(func.count(GuardrailRecord.id)).where(
                GuardrailRecord.action_taken == "allow"
            )
        )
        or 0
    )
    total_pii = (
        db.scalar(
            select(func.coalesce(func.sum(GuardrailRecord.pii_redacted_count), 0))
        )
        or 0
    )
    avg_latency = db.scalar(select(func.avg(GuardrailRecord.latency_ms)))

    threat_rows = db.execute(
        select(GuardrailRecord.risk_category, func.count(GuardrailRecord.id))
        .where(GuardrailRecord.risk_category != "none")
        .group_by(GuardrailRecord.risk_category)
    ).all()
    threat_classification: Dict[str, int] = {
        str(cat): int(cnt) for cat, cnt in threat_rows if cat
    }

    return GuardrailSummaryResponse(
        total_checks=total_checks,
        input_checks=input_checks,
        output_checks=output_checks,
        passed_checks=passed_checks,
        accepted_prompts=accepted_prompts,
        blocked_prompts=blocked_prompts,
        sanitized_outputs=sanitized_outputs,
        prompt_injections=prompt_injections,
        unsafe_outputs=unsafe_outputs,
        blocked_checks=blocked_checks,
        redacted_checks=redacted_checks,
        total_pii_redacted=int(total_pii),
        avg_latency_ms=round(float(avg_latency), 2) if avg_latency is not None else None,
        action_breakdown={
            "allow": int(allowed_checks),
            "block": int(blocked_checks),
            "redact": int(redacted_checks),
        },
        threat_classification=threat_classification,
        engine_ready=True,
        engine_name="Guardrails AI",
        active_validators=ACTIVE_VALIDATORS,
    )
