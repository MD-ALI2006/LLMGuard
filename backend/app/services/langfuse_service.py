import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from langfuse import Langfuse

from app.core.config import settings
from app.core.logging import logger


@dataclass
class LangfuseConnectionStatus:
    configured: bool
    verified: bool
    base_url: str
    status: str
    detail: str


@dataclass
class LangfuseEmitResult:
    trace_id: str
    langfuse_url: Optional[str]
    langfuse_synced: bool
    sync_status: str  # "synced" | "local_only" | "sync_failed"
    sync_error: Optional[str] = None


_client_cache: Dict[tuple, Langfuse] = {}
_auth_cache: Dict[tuple, tuple[bool, float, str]] = {}
_AUTH_CACHE_TTL_SECONDS = 30.0


def _get_client() -> Optional[Langfuse]:
    if not settings.is_langfuse_configured:
        return None
    cache_key = (
        settings.langfuse_public_key.strip(),
        settings.langfuse_secret_key.strip(),
        settings.effective_langfuse_base_url,
    )
    if cache_key not in _client_cache:
        _client_cache[cache_key] = Langfuse(
            public_key=cache_key[0],
            secret_key=cache_key[1],
            base_url=cache_key[2],
        )
    return _client_cache[cache_key]


def clear_langfuse_cache() -> None:
    _client_cache.clear()
    _auth_cache.clear()


def verify_langfuse_connection(force: bool = False) -> LangfuseConnectionStatus:
    """Verify Langfuse Cloud connectivity using real auth_check()."""
    base_url = settings.effective_langfuse_base_url
    if not settings.is_langfuse_configured:
        return LangfuseConnectionStatus(
            configured=False,
            verified=False,
            base_url=base_url,
            status="not_configured",
            detail="LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are not set in backend/.env.",
        )

    cache_key = (
        settings.langfuse_public_key.strip(),
        settings.langfuse_secret_key.strip(),
        base_url,
    )
    now = time.monotonic()
    if not force and cache_key in _auth_cache:
        ok, checked_at, detail = _auth_cache[cache_key]
        if (now - checked_at) < _AUTH_CACHE_TTL_SECONDS:
            return LangfuseConnectionStatus(
                configured=True,
                verified=ok,
                base_url=base_url,
                status="connected" if ok else "auth_failed",
                detail=detail,
            )

    try:
        client = _get_client()
        ok = bool(client and client.auth_check())
        detail = (
            f"Verified Langfuse Cloud connection ({base_url})."
            if ok
            else "Langfuse auth_check() failed. Verify API keys and base URL."
        )
        _auth_cache[cache_key] = (ok, now, detail)
        return LangfuseConnectionStatus(
            configured=True,
            verified=ok,
            base_url=base_url,
            status="connected" if ok else "auth_failed",
            detail=detail,
        )
    except Exception as exc:
        detail = f"Langfuse Cloud unreachable or rejected authentication: {exc}"
        _auth_cache[cache_key] = (False, now, detail)
        return LangfuseConnectionStatus(
            configured=True,
            verified=False,
            base_url=base_url,
            status="unreachable",
            detail=detail,
        )


def _make_trace_id(client: Optional[Langfuse]) -> str:
    if client is not None:
        try:
            return client.create_trace_id()
        except Exception:
            pass
    return uuid.uuid4().hex


def emit_chat_trace(
    *,
    trace_name: str,
    model_name: str,
    prompt: str,
    response_text: Optional[str],
    status: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    metadata: Dict[str, Any],
    input_guardrail_info: Optional[Dict[str, Any]] = None,
    output_guardrail_info: Optional[Dict[str, Any]] = None,
    error_message: Optional[str] = None,
) -> LangfuseEmitResult:
    """Emit a full chat pipeline trace (guardrails + generation) to Langfuse Cloud with local fallback."""
    client = _get_client()
    trace_id = _make_trace_id(client)

    if client is None:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="local_only",
            sync_error=None,
        )

    conn = verify_langfuse_connection()
    if not conn.verified:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=conn.detail,
        )

    try:
        level = "ERROR" if status == "error" else ("WARNING" if status == "blocked" else "DEFAULT")
        root = client.start_observation(
            trace_context={"trace_id": trace_id},
            name=trace_name,
            as_type="span",
            input={"prompt": prompt},
            output={"response": response_text} if response_text is not None else {"error": error_message},
            level=level,
            status_message=error_message,
            metadata=metadata,
        )

        if input_guardrail_info is not None:
            in_obs = root.start_observation(
                name="input-guardrails",
                as_type="guardrail",
                input={"prompt": prompt},
                output=input_guardrail_info,
                level="WARNING" if not input_guardrail_info.get("passed", True) else "DEFAULT",
            )
            in_obs.end()

        if status != "blocked" or input_guardrail_info is None or input_guardrail_info.get("passed", True):
            gen_obs = root.start_observation(
                name="gemini-generation",
                as_type="generation",
                model=model_name,
                input={"prompt": prompt},
                output={"text": response_text} if response_text is not None else {"error": error_message},
                usage_details={
                    "input": prompt_tokens,
                    "output": completion_tokens,
                    "total": total_tokens,
                },
                level="ERROR" if status == "error" else "DEFAULT",
                status_message=error_message,
            )
            gen_obs.end()

        if output_guardrail_info is not None:
            out_obs = root.start_observation(
                name="output-guardrails",
                as_type="guardrail",
                output=output_guardrail_info,
                level="WARNING" if not output_guardrail_info.get("passed", True) else "DEFAULT",
            )
            out_obs.end()

        root.end()
        client.flush()
        trace_url = client.get_trace_url(trace_id=trace_id) or (
            f"{settings.effective_langfuse_base_url}/trace/{trace_id}"
        )
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=trace_url,
            langfuse_synced=True,
            sync_status="synced",
            sync_error=None,
        )
    except Exception as exc:
        logger.warning("Langfuse chat trace emit failed: %s", exc)
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=str(exc),
        )


def emit_guardrail_trace(
    *,
    direction: str,
    input_preview: str,
    verdict: str,
    risk_category: str,
    severity: str,
    reason: str,
    latency_ms: float,
    metadata: Dict[str, Any],
) -> LangfuseEmitResult:
    """Emit a standalone guardrail inspection observation to Langfuse Cloud."""
    client = _get_client()
    trace_id = _make_trace_id(client)

    if client is None:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="local_only",
        )

    conn = verify_langfuse_connection()
    if not conn.verified:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=conn.detail,
        )

    try:
        obs = client.start_observation(
            trace_context={"trace_id": trace_id},
            name=f"guardrails-{direction}",
            as_type="guardrail",
            input={"text_preview": input_preview[:500]},
            output={
                "verdict": verdict,
                "risk_category": risk_category,
                "severity": severity,
                "reason": reason,
            },
            level="WARNING" if verdict in ("BLOCK", "SANITIZE") else "DEFAULT",
            metadata={**metadata, "latency_ms": latency_ms},
        )
        obs.end()
        client.flush()
        trace_url = client.get_trace_url(trace_id=trace_id) or (
            f"{settings.effective_langfuse_base_url}/trace/{trace_id}"
        )
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=trace_url,
            langfuse_synced=True,
            sync_status="synced",
        )
    except Exception as exc:
        logger.warning("Langfuse guardrail trace emit failed: %s", exc)
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=str(exc),
        )


def emit_evaluation_trace(
    *,
    run_name: str,
    judge_model: str,
    input_prompt: str,
    actual_output: str,
    faithfulness_score: Optional[float],
    answer_relevance_score: Optional[float],
    hallucination_score: Optional[float],
    passed: bool,
    status: str,
    linked_trace_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> LangfuseEmitResult:
    """Emit a DeepEval evaluation observation and attach numeric scores in Langfuse Cloud."""
    client = _get_client()
    trace_id = linked_trace_id or _make_trace_id(client)

    if client is None:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="local_only",
        )

    conn = verify_langfuse_connection()
    if not conn.verified:
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=conn.detail,
        )

    try:
        obs = client.start_observation(
            trace_context={"trace_id": trace_id},
            name=f"deepeval-{run_name}",
            as_type="evaluator",
            model=judge_model,
            input={"prompt": input_prompt[:500]},
            output={
                "actual_output": actual_output[:500],
                "passed": passed,
                "status": status,
            },
            level="ERROR" if status == "failed" else "DEFAULT",
            metadata=metadata or {},
        )
        obs.end()

        if faithfulness_score is not None:
            client.create_score(
                trace_id=trace_id,
                name="faithfulness",
                value=float(faithfulness_score),
            )
        if answer_relevance_score is not None:
            client.create_score(
                trace_id=trace_id,
                name="answer_relevancy",
                value=float(answer_relevance_score),
            )
        if hallucination_score is not None:
            client.create_score(
                trace_id=trace_id,
                name="hallucination_risk",
                value=float(hallucination_score),
            )

        client.flush()
        trace_url = client.get_trace_url(trace_id=trace_id) or (
            f"{settings.effective_langfuse_base_url}/trace/{trace_id}"
        )
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=trace_url,
            langfuse_synced=True,
            sync_status="synced",
        )
    except Exception as exc:
        logger.warning("Langfuse evaluation trace emit failed: %s", exc)
        return LangfuseEmitResult(
            trace_id=trace_id,
            langfuse_url=None,
            langfuse_synced=False,
            sync_status="sync_failed",
            sync_error=str(exc),
        )


def flush_langfuse() -> None:
    client = _get_client()
    if client is not None:
        try:
            client.flush()
        except Exception:
            pass
