import csv
import io
import json
from datetime import datetime, timezone
from typing import Literal
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import GuardrailRecord
from app.schemas.reports import (
    EvaluationReportResponse,
    ObservabilityReportResponse,
    SafetyReportResponse,
    SystemReportResponse,
)
from app.services import (
    chat_service,
    evaluation_service,
    guardrails_service,
    observability_service,
    system_service,
)


ReportType = Literal["system", "evaluation", "safety", "observability"]
ExportFormat = Literal["json", "csv", "markdown"]


def get_system_report(db: Session, limit: int = 20) -> SystemReportResponse:
    return SystemReportResponse(
        platform_version=settings.app_version,
        generated_at=datetime.now(timezone.utc),
        summary=system_service.get_system_summary(db),
        metrics=system_service.get_system_metrics(db),
        evaluation_summary=evaluation_service.get_evaluation_summary(db),
        guardrails_summary=guardrails_service.get_guardrails_summary(db),
        observability_summary=observability_service.get_observability_summary(db),
        recent_interactions=chat_service.get_chat_history(db, limit=limit, offset=0).items,
    )


def get_evaluation_report(db: Session, limit: int = 50) -> EvaluationReportResponse:
    return EvaluationReportResponse(
        platform_version=settings.app_version,
        generated_at=datetime.now(timezone.utc),
        summary=evaluation_service.get_evaluation_summary(db),
        records=evaluation_service.get_evaluation_history(db, limit=limit, offset=0).items,
    )


def get_safety_report(db: Session, limit: int = 50) -> SafetyReportResponse:
    incident_rows = db.scalars(
        select(GuardrailRecord)
        .where(GuardrailRecord.action_taken != "allow")
        .order_by(desc(GuardrailRecord.created_at))
        .limit(limit)
    ).all()

    return SafetyReportResponse(
        platform_version=settings.app_version,
        generated_at=datetime.now(timezone.utc),
        summary=guardrails_service.get_guardrails_summary(db),
        recent_incidents=[
            guardrails_service._to_guardrail_out(row) for row in incident_rows
        ],
        records=guardrails_service.get_guardrails_history(db, limit=limit, offset=0).items,
    )


def get_observability_report(
    db: Session, limit: int = 50
) -> ObservabilityReportResponse:
    db_ok = system_service.check_database_connected(db)
    summary = observability_service.get_observability_summary(db)
    local_status = (
        f"SQLite active ({summary.local_only_traces} local-only, "
        f"{summary.sync_failed_traces} sync-failed, {summary.langfuse_synced_traces} cloud-synced)"
        if db_ok
        else "SQLite unavailable"
    )
    return ObservabilityReportResponse(
        platform_version=settings.app_version,
        generated_at=datetime.now(timezone.utc),
        summary=summary,
        langfuse_health=observability_service.get_observability_health(),
        local_telemetry_status=local_status,
        traces=observability_service.get_observability_traces(
            db, limit=limit, offset=0
        ).items,
    )


def _fmt_pct(val: float | None) -> str:
    return f"{round(val * 100, 1)}%" if val is not None else "N/A"


def _fmt_num(val: float | int | None, suffix: str = "") -> str:
    return f"{val}{suffix}" if val is not None else "N/A"


def export_report_content(
    db: Session, report_type: ReportType, fmt: ExportFormat, limit: int = 50
) -> tuple[str, str, str]:
    """Return (content_string, media_type, filename) generated strictly from real DB records."""
    if report_type == "system":
        report = get_system_report(db, limit=limit)
    elif report_type == "evaluation":
        report = get_evaluation_report(db, limit=limit)
    elif report_type == "safety":
        report = get_safety_report(db, limit=limit)
    else:
        report = get_observability_report(db, limit=limit)

    if fmt == "json":
        content = json.dumps(report.model_dump(mode="json"), indent=2)
        return content, "application/json", f"llmguard-{report_type}-report.json"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)

        if report_type == "system":
            writer.writerow(
                [
                    "id",
                    "created_at",
                    "model_name",
                    "status",
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                    "latency_ms",
                    "trace_id",
                    "prompt",
                ]
            )
            for item in report.recent_interactions:
                writer.writerow(
                    [
                        item.id,
                        item.created_at.isoformat(),
                        item.model_name,
                        item.status,
                        item.prompt_tokens,
                        item.completion_tokens,
                        item.total_tokens,
                        item.latency_ms,
                        item.trace_id or "",
                        item.prompt,
                    ]
                )
        elif report_type == "evaluation":
            writer.writerow(
                [
                    "id",
                    "created_at",
                    "run_name",
                    "category",
                    "judge_model",
                    "faithfulness_score",
                    "answer_relevance_score",
                    "hallucination_score",
                    "factual_grounding_status",
                    "passed",
                    "status",
                    "duration_ms",
                ]
            )
            for rec in report.records:
                writer.writerow(
                    [
                        rec.id,
                        rec.created_at.isoformat(),
                        rec.run_name,
                        rec.category,
                        rec.judge_model,
                        rec.faithfulness_score,
                        rec.answer_relevance_score,
                        rec.hallucination_score,
                        rec.factual_grounding_status or "",
                        rec.passed,
                        rec.status,
                        rec.duration_ms,
                    ]
                )
        elif report_type == "safety":
            writer.writerow(
                [
                    "id",
                    "created_at",
                    "direction",
                    "verdict",
                    "action_taken",
                    "risk_category",
                    "severity",
                    "pii_redacted_count",
                    "latency_ms",
                    "reason",
                ]
            )
            for rec in report.records:
                writer.writerow(
                    [
                        rec.id,
                        rec.created_at.isoformat(),
                        rec.direction,
                        rec.verdict,
                        rec.action_taken,
                        rec.risk_category,
                        rec.severity,
                        rec.pii_redacted_count,
                        rec.latency_ms,
                        rec.reason or "",
                    ]
                )
        else:
            writer.writerow(
                [
                    "trace_id",
                    "created_at",
                    "operation",
                    "model_name",
                    "status",
                    "sync_status",
                    "total_latency_ms",
                    "llm_latency_ms",
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                ]
            )
            for tr in report.traces:
                writer.writerow(
                    [
                        tr.trace_id,
                        tr.created_at.isoformat(),
                        tr.operation,
                        tr.model_name,
                        tr.status,
                        tr.sync_status,
                        tr.total_latency_ms,
                        tr.llm_latency_ms,
                        tr.prompt_tokens,
                        tr.completion_tokens,
                        tr.total_tokens,
                    ]
                )

        return buf.getvalue(), "text/csv", f"llmguard-{report_type}-report.csv"

    # Markdown format
    lines: list[str] = []
    ts = report.generated_at.isoformat()
    ver = report.platform_version

    if report_type == "system":
        m = report.metrics
        ev = report.evaluation_summary
        gr = report.guardrails_summary
        ob = report.observability_summary
        lines.extend(
            [
                "# LLMGuard — System Summary Report",
                "",
                f"- **Generated At:** {ts}",
                f"- **Platform Version:** {ver}",
                f"- **Database Connected:** {report.summary.database_connected}",
                "",
                "## LLM Request & Token Metrics",
                f"- **Total LLM Requests:** {m.total_requests}",
                f"- **Successful Requests:** {m.completed_requests}",
                f"- **Blocked Requests:** {m.blocked_requests}",
                f"- **Failed Requests:** {m.error_requests}",
                f"- **Average Latency:** {_fmt_num(m.avg_latency_ms, ' ms')}",
                f"- **Tokens (Prompt / Completion / Total):** {m.prompt_tokens} / {m.completion_tokens} / {m.total_tokens}",
                "",
                "## Subsystem Summaries",
                f"- **Evaluations:** {ev.total_runs} runs ({ev.passed_runs} passed, {ev.failed_runs} failed) · Avg Faithfulness: {_fmt_pct(ev.avg_faithfulness)} · Avg Relevance: {_fmt_pct(ev.avg_answer_relevance)} · Hallucination Risk: {_fmt_pct(ev.avg_hallucination_rate)}",
                f"- **Guardrails:** {gr.total_checks} scans ({gr.accepted_prompts} allowed inputs, {gr.blocked_prompts} blocked inputs, {gr.sanitized_outputs} sanitized outputs, {gr.unsafe_outputs} unsafe outputs)",
                f"- **Observability:** {ob.total_traces} traces ({ob.langfuse_synced_traces} synced to Langfuse, {ob.local_only_traces} local-only)",
                "",
                "## Recent LLM Interactions",
                "| Timestamp | Model | Status | Latency (ms) | Tokens | Prompt |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        for item in report.recent_interactions:
            prompt_clean = item.prompt.replace("|", "\\|").replace("\n", " ")[:80]
            lines.append(
                f"| {item.created_at.isoformat()} | {item.model_name} | {item.status} | {item.latency_ms} | {item.total_tokens} | {prompt_clean} |"
            )
    elif report_type == "evaluation":
        ev = report.summary
        lines.extend(
            [
                "# LLMGuard — LLM Evaluation Report",
                "",
                f"- **Generated At:** {ts}",
                f"- **Platform Version:** {ver}",
                f"- **Judge Model:** {ev.judge_model}",
                "",
                "## Evaluation Summary",
                f"- **Total Evaluations:** {ev.total_runs}",
                f"- **Passed Evaluations:** {ev.passed_runs}",
                f"- **Failed / Non-Passing Evaluations:** {ev.total_runs - ev.passed_runs}",
                f"- **Average Faithfulness:** {_fmt_pct(ev.avg_faithfulness)}",
                f"- **Average Answer Relevance:** {_fmt_pct(ev.avg_answer_relevance)}",
                f"- **Hallucination Risk:** {_fmt_pct(ev.avg_hallucination_rate)}",
                "",
                "## Recent Evaluation Cases",
                "| Run Name | Category | Faithfulness | Relevance | Hallucination Risk | Passed |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for rec in report.records:
            lines.append(
                f"| {rec.run_name.replace('|', '/')} | {rec.category} | {_fmt_pct(rec.faithfulness_score)} | {_fmt_pct(rec.answer_relevance_score)} | {_fmt_pct(rec.hallucination_score)} | {rec.passed} |"
            )
    elif report_type == "safety":
        gr = report.summary
        lines.extend(
            [
                "# LLMGuard — Safety Audit Report",
                "",
                f"- **Generated At:** {ts}",
                f"- **Platform Version:** {ver}",
                "",
                "## Safety Summary",
                f"- **Total Inspected Inputs & Outputs:** {gr.total_checks} ({gr.input_checks} inputs, {gr.output_checks} outputs)",
                f"- **Allowed Requests:** {gr.action_breakdown.get('allow', 0)}",
                f"- **Blocked Requests:** {gr.blocked_checks}",
                f"- **Sanitized Outputs:** {gr.sanitized_outputs}",
                f"- **Threat Categories:** {json.dumps(gr.threat_classification)}",
                "",
                "## Recent Security Incidents",
                "| Timestamp | Direction | Verdict | Category | Severity | Reason |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for inc in report.recent_incidents:
            reason_clean = (inc.reason or "").replace("|", "\\|").replace("\n", " ")[:100]
            lines.append(
                f"| {inc.created_at.isoformat()} | {inc.direction} | {inc.verdict} | {inc.risk_category} | {inc.severity} | {reason_clean} |"
            )
    else:
        ob = report.summary
        lf = report.langfuse_health
        lines.extend(
            [
                "# LLMGuard — Observability Report",
                "",
                f"- **Generated At:** {ts}",
                f"- **Platform Version:** {ver}",
                f"- **Langfuse Connection Status:** {lf.status} (verified={lf.langfuse_verified})",
                f"- **Local Telemetry Status:** {report.local_telemetry_status}",
                "",
                "## Telemetry Summary",
                f"- **Total Traces:** {ob.total_traces}",
                f"- **Average Latency:** {_fmt_num(ob.avg_total_latency_ms, ' ms')}",
                f"- **Input Tokens:** {ob.total_prompt_tokens}",
                f"- **Output Tokens:** {ob.total_completion_tokens}",
                f"- **Total Tokens:** {ob.total_tokens}",
                f"- **Errors & Blocked Requests:** {ob.error_traces} errors, {ob.blocked_traces} blocked",
                "",
                "## Recent Traces",
                "| Trace ID | Operation | Model | Status | Sync Status | Latency (ms) | Tokens |",
                "| --- | --- | --- | --- | --- | ---: | ---: |",
            ]
        )
        for tr in report.traces:
            lines.append(
                f"| {tr.trace_id} | {tr.operation} | {tr.model_name} | {tr.status} | {tr.sync_status} | {tr.total_latency_ms} | {tr.total_tokens} |"
            )

    return "\n".join(lines) + "\n", "text/markdown", f"llmguard-{report_type}-report.md"
