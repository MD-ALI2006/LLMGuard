import json
import time
import uuid
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import GuardrailRecord, LLMInteraction, ObservabilityTrace
from app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageTurn,
    ChatRequest,
    LLMInteractionOut,
)
from app.services import langfuse_service
from app.services.gemini_service import (
    GeminiAPIError,
    GeminiConfigError,
    generate_chat_response,
)
from app.services.guardrails_engine import (
    GuardrailInspectionResult,
    run_guardrails_inspection,
)


def _load_session_history(db: Session, session_id: str) -> List[ChatMessageTurn]:
    rows = db.scalars(
        select(LLMInteraction)
        .where(
            LLMInteraction.session_id == session_id,
            LLMInteraction.status == "completed",
        )
        .order_by(asc(LLMInteraction.created_at))
    ).all()

    turns: List[ChatMessageTurn] = []
    for row in rows:
        turns.append(ChatMessageTurn(role="user", content=row.sanitized_prompt or row.prompt))
        if row.final_response:
            turns.append(ChatMessageTurn(role="assistant", content=row.final_response))
    return turns


def _build_guardrail_record(
    interaction_id: str, res: GuardrailInspectionResult
) -> GuardrailRecord:
    return GuardrailRecord(
        id=str(uuid.uuid4()),
        interaction_id=interaction_id,
        direction=res.direction,
        input_text=res.input_text,
        sanitized_text=res.sanitized_text,
        passed=res.passed,
        action_taken=res.action_taken,
        risk_category=res.risk_category,
        severity=res.severity,
        reason=res.reason,
        matched_validators_json=json.dumps(res.matched_validators),
        redaction_categories_json=json.dumps(res.redaction_categories),
        violations_json=json.dumps(res.violations),
        pii_redacted_count=res.pii_redacted_count,
        latency_ms=res.latency_ms,
    )


def _guard_meta(res: Optional[GuardrailInspectionResult]) -> Optional[dict]:
    if res is None:
        return None
    return {
        "passed": res.passed,
        "verdict": res.verdict,
        "risk_category": res.risk_category,
        "severity": res.severity,
        "reason": res.reason,
        "pii_redacted_count": res.pii_redacted_count,
        "latency_ms": res.latency_ms,
    }


def execute_chat(db: Session, payload: ChatRequest) -> LLMInteractionOut:
    """Execute bidirectional Guardrails AI + Gemini chat and record Langfuse + SQLite traces."""
    interaction_id = str(uuid.uuid4())
    session_id = payload.session_id or str(uuid.uuid4())
    target_model = (payload.model or settings.gemini_model).strip() or settings.gemini_model

    # 1. Input Guardrails (before calling Gemini)
    input_guard: Optional[GuardrailInspectionResult] = None
    effective_prompt = payload.prompt
    if payload.enable_input_guardrails:
        input_guard = run_guardrails_inspection(
            text=payload.prompt,
            direction="input",
            redact_pii=payload.redact_pii,
        )
        effective_prompt = input_guard.sanitized_text

        if not input_guard.passed:
            meta = {
                "session_id": session_id,
                "blocked_stage": "input",
                "risk_category": input_guard.risk_category,
                "severity": input_guard.severity,
            }
            emit_res = langfuse_service.emit_chat_trace(
                trace_name="playground-chat",
                model_name=target_model,
                prompt=effective_prompt,
                response_text=None,
                status="blocked",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                metadata=meta,
                input_guardrail_info=_guard_meta(input_guard),
                error_message=input_guard.reason,
            )

            interaction = LLMInteraction(
                id=interaction_id,
                session_id=session_id,
                model_name=target_model,
                system_prompt=payload.system_prompt,
                prompt=payload.prompt,
                sanitized_prompt=input_guard.sanitized_text,
                context=payload.context,
                response=None,
                final_response=None,
                status="blocked_input",
                input_guardrail_passed=False,
                output_guardrail_passed=False,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=input_guard.latency_ms,
                trace_id=emit_res.trace_id,
                error_message=input_guard.reason,
            )
            db.add(interaction)
            db.flush()
            db.add(_build_guardrail_record(interaction_id, input_guard))
            db.add(
                ObservabilityTrace(
                    interaction_id=interaction_id,
                    trace_id=emit_res.trace_id,
                    operation="chat",
                    trace_name="playground-chat",
                    model_name=target_model,
                    status="blocked",
                    input_guardrail_ms=input_guard.latency_ms,
                    llm_latency_ms=0.0,
                    output_guardrail_ms=0.0,
                    total_latency_ms=input_guard.latency_ms,
                    langfuse_url=emit_res.langfuse_url,
                    langfuse_synced=emit_res.langfuse_synced,
                    sync_status=emit_res.sync_status,
                    sync_error=emit_res.sync_error,
                    metadata_json=json.dumps(meta),
                )
            )
            db.commit()
            db.refresh(interaction)
            out = LLMInteractionOut.model_validate(interaction)
            out.guardrail_summary = {
                "input_verdict": input_guard.verdict,
                "input_risk_category": input_guard.risk_category,
                "input_severity": input_guard.severity,
                "input_matched_validators": input_guard.matched_validators,
                "output_verdict": "SKIPPED",
            }
            return out

    history = payload.history
    if not history and payload.session_id:
        history = _load_session_history(db, payload.session_id)

    # 2. Google Gemini Generation
    start = time.perf_counter()
    try:
        result = generate_chat_response(
            prompt=effective_prompt,
            history=history,
            model=target_model,
            system_prompt=payload.system_prompt,
            context=payload.context,
            temperature=payload.temperature,
            max_tokens=payload.max_tokens,
        )
    except GeminiConfigError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        trace_id = _persist_failed_interaction(
            db=db,
            interaction_id=interaction_id,
            session_id=session_id,
            model_name=target_model,
            payload=payload,
            sanitized_prompt=effective_prompt,
            input_guard=input_guard,
            latency_ms=elapsed_ms + (input_guard.latency_ms if input_guard else 0.0),
            error_message=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": str(exc),
                "request_id": interaction_id,
                "trace_id": trace_id,
                "subsystem": "gemini",
            },
        ) from exc
    except GeminiAPIError as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        trace_id = _persist_failed_interaction(
            db=db,
            interaction_id=interaction_id,
            session_id=session_id,
            model_name=target_model,
            payload=payload,
            sanitized_prompt=effective_prompt,
            input_guard=input_guard,
            latency_ms=elapsed_ms + (input_guard.latency_ms if input_guard else 0.0),
            error_message=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": str(exc),
                "request_id": interaction_id,
                "trace_id": trace_id,
                "subsystem": "gemini",
            },
        ) from exc

    # 3. Output Guardrails (before displaying AI response)
    output_guard: Optional[GuardrailInspectionResult] = None
    final_response: Optional[str] = result.text
    interaction_status = "completed"
    output_passed = True
    error_message: Optional[str] = None

    if payload.enable_output_guardrails:
        output_guard = run_guardrails_inspection(
            text=result.text,
            direction="output",
            redact_pii=payload.redact_pii,
        )
        if not output_guard.passed:
            interaction_status = "blocked_output"
            output_passed = False
            final_response = None
            error_message = output_guard.reason
        else:
            final_response = output_guard.sanitized_text

    in_ms = input_guard.latency_ms if input_guard else 0.0
    out_ms = output_guard.latency_ms if output_guard else 0.0
    total_ms = round(in_ms + result.latency_ms + out_ms, 2)

    was_sanitized = (
        (input_guard is not None and input_guard.action_taken == "redact")
        or (output_guard is not None and output_guard.action_taken == "redact")
    )
    if not output_passed:
        trace_status = "blocked"
    elif was_sanitized:
        trace_status = "sanitized"
    else:
        trace_status = "success"

    trace_meta = {
        "session_id": session_id,
        "history_turns": len(history),
        "has_context": bool(payload.context),
        "input_verdict": input_guard.verdict if input_guard else "BYPASSED",
        "output_verdict": output_guard.verdict if output_guard else "BYPASSED",
    }

    emit_res = langfuse_service.emit_chat_trace(
        trace_name="playground-chat",
        model_name=result.model_name,
        prompt=effective_prompt,
        response_text=final_response,
        status=trace_status,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        metadata=trace_meta,
        input_guardrail_info=_guard_meta(input_guard),
        output_guardrail_info=_guard_meta(output_guard),
        error_message=error_message,
    )

    interaction = LLMInteraction(
        id=interaction_id,
        session_id=session_id,
        model_name=result.model_name,
        system_prompt=payload.system_prompt,
        prompt=payload.prompt,
        sanitized_prompt=effective_prompt,
        context=payload.context,
        response=result.text,
        final_response=final_response,
        status=interaction_status,
        input_guardrail_passed=True,
        output_guardrail_passed=output_passed,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        latency_ms=total_ms,
        trace_id=emit_res.trace_id,
        error_message=error_message,
    )
    db.add(interaction)
    db.flush()

    if input_guard is not None:
        db.add(_build_guardrail_record(interaction_id, input_guard))
    if output_guard is not None:
        db.add(_build_guardrail_record(interaction_id, output_guard))

    trace = ObservabilityTrace(
        interaction_id=interaction_id,
        trace_id=emit_res.trace_id,
        operation="chat",
        trace_name="playground-chat",
        model_name=result.model_name,
        status=trace_status,
        input_guardrail_ms=in_ms,
        llm_latency_ms=result.latency_ms,
        output_guardrail_ms=out_ms,
        total_latency_ms=total_ms,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        langfuse_url=emit_res.langfuse_url,
        langfuse_synced=emit_res.langfuse_synced,
        sync_status=emit_res.sync_status,
        sync_error=emit_res.sync_error,
        metadata_json=json.dumps(trace_meta),
    )
    db.add(trace)
    db.commit()
    db.refresh(interaction)

    out = LLMInteractionOut.model_validate(interaction)
    out.guardrail_summary = {
        "input_verdict": input_guard.verdict if input_guard else "BYPASSED",
        "input_pii_redacted": input_guard.pii_redacted_count if input_guard else 0,
        "output_verdict": output_guard.verdict if output_guard else "BYPASSED",
        "output_risk_category": output_guard.risk_category if output_guard else "none",
        "output_pii_redacted": output_guard.pii_redacted_count if output_guard else 0,
    }
    return out


def _persist_failed_interaction(
    db: Session,
    interaction_id: str,
    session_id: str,
    model_name: str,
    payload: ChatRequest,
    sanitized_prompt: str,
    input_guard: Optional[GuardrailInspectionResult],
    latency_ms: float,
    error_message: str,
) -> str:
    meta = {"session_id": session_id, "error": error_message}
    emit_res = langfuse_service.emit_chat_trace(
        trace_name="playground-chat",
        model_name=model_name,
        prompt=sanitized_prompt,
        response_text=None,
        status="error",
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        metadata=meta,
        input_guardrail_info=_guard_meta(input_guard),
        error_message=error_message,
    )

    interaction = LLMInteraction(
        id=interaction_id,
        session_id=session_id,
        model_name=model_name,
        system_prompt=payload.system_prompt,
        prompt=payload.prompt,
        sanitized_prompt=sanitized_prompt,
        context=payload.context,
        response=None,
        final_response=None,
        status="error",
        input_guardrail_passed=True,
        output_guardrail_passed=False,
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
        latency_ms=latency_ms,
        trace_id=emit_res.trace_id,
        error_message=error_message,
    )
    db.add(interaction)
    db.flush()

    if input_guard is not None:
        db.add(_build_guardrail_record(interaction_id, input_guard))

    trace = ObservabilityTrace(
        interaction_id=interaction_id,
        trace_id=emit_res.trace_id,
        operation="chat",
        trace_name="playground-chat",
        model_name=model_name,
        status="error",
        input_guardrail_ms=input_guard.latency_ms if input_guard else 0.0,
        total_latency_ms=latency_ms,
        langfuse_url=emit_res.langfuse_url,
        langfuse_synced=emit_res.langfuse_synced,
        sync_status=emit_res.sync_status,
        sync_error=emit_res.sync_error,
        metadata_json=json.dumps(meta),
    )
    db.add(trace)
    db.commit()
    return emit_res.trace_id


def get_chat_history(
    db: Session,
    session_id: Optional[str] = None,
    limit: int = 25,
    offset: int = 0,
) -> ChatHistoryResponse:
    base_query = select(LLMInteraction)
    count_query = select(func.count(LLMInteraction.id))

    if session_id:
        base_query = base_query.where(LLMInteraction.session_id == session_id)
        count_query = count_query.where(LLMInteraction.session_id == session_id)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        base_query.order_by(desc(LLMInteraction.created_at))
        .offset(offset)
        .limit(limit)
    ).all()
    return ChatHistoryResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[LLMInteractionOut.model_validate(row) for row in rows],
    )
