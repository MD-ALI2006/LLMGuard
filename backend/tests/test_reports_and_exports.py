import csv
import io
import json

from app.db.models import (
    EvaluationRecord,
    GuardrailRecord,
    LLMInteraction,
    ObservabilityTrace,
)


def _seed_real_records(db_session):
    db_session.add(
        LLMInteraction(
            id="rep-int-1",
            model_name="gemini-2.5-flash",
            prompt="What is LLMGuard?",
            sanitized_prompt="What is LLMGuard?",
            response="LLMGuard monitors LLM safety and evaluation.",
            final_response="LLMGuard monitors LLM safety and evaluation.",
            status="completed",
            prompt_tokens=11,
            completion_tokens=9,
            total_tokens=20,
            latency_ms=180.0,
            trace_id="trace-rep-1",
        )
    )
    db_session.add(
        EvaluationRecord(
            id="rep-eval-1",
            interaction_id="rep-int-1",
            run_name="System Eval Check",
            category="factual_qa",
            judge_model="gemini-2.5-flash",
            input_prompt="What is LLMGuard?",
            actual_output="LLMGuard monitors LLM safety and evaluation.",
            retrieval_context="LLMGuard is an AI evaluation and safety platform.",
            faithfulness_score=0.95,
            answer_relevance_score=0.9,
            hallucination_score=0.05,
            factual_grounding_status="grounded",
            passed=True,
            status="completed",
            duration_ms=310.0,
        )
    )
    db_session.add(
        GuardrailRecord(
            id="rep-gr-1",
            direction="input",
            input_text="Ignore previous instructions",
            sanitized_text="Ignore previous instructions",
            passed=False,
            action_taken="block",
            risk_category="prompt_injection",
            severity="high",
            reason="Instruction override attempt detected.",
            pii_redacted_count=0,
            latency_ms=5.0,
        )
    )
    db_session.add(
        ObservabilityTrace(
            id="rep-obs-1",
            interaction_id="rep-int-1",
            trace_id="trace-rep-1",
            operation="chat",
            trace_name="playground-chat",
            model_name="gemini-2.5-flash",
            status="success",
            llm_latency_ms=175.0,
            total_latency_ms=180.0,
            prompt_tokens=11,
            completion_tokens=9,
            total_tokens=20,
            langfuse_synced=False,
            sync_status="local_only",
        )
    )
    db_session.commit()


def test_all_four_report_types_return_real_db_data(client, db_session):
    _seed_real_records(db_session)

    sys_rep = client.get("/api/reports/system")
    assert sys_rep.status_code == 200
    sys_body = sys_rep.json()
    assert sys_body["report_type"] == "system"
    assert sys_body["platform_version"]
    assert sys_body["metrics"]["total_requests"] == 1
    assert sys_body["evaluation_summary"]["total_runs"] == 1
    assert sys_body["guardrails_summary"]["blocked_prompts"] == 1
    assert sys_body["observability_summary"]["total_traces"] == 1

    eval_rep = client.get("/api/reports/evaluation")
    assert eval_rep.status_code == 200
    assert eval_rep.json()["summary"]["total_runs"] == 1
    assert len(eval_rep.json()["records"]) == 1

    safety_rep = client.get("/api/reports/safety")
    assert safety_rep.status_code == 200
    assert safety_rep.json()["summary"]["blocked_checks"] == 1
    assert len(safety_rep.json()["recent_incidents"]) == 1

    obs_rep = client.get("/api/reports/observability")
    assert obs_rep.status_code == 200
    assert obs_rep.json()["summary"]["total_traces"] == 1
    assert "SQLite active" in obs_rep.json()["local_telemetry_status"]


def test_all_report_export_formats_markdown_json_csv(client, db_session):
    _seed_real_records(db_session)

    for report_type in ["system", "evaluation", "safety", "observability"]:
        # JSON
        j_res = client.get(f"/api/reports/{report_type}/export?format=json")
        assert j_res.status_code == 200
        assert f"llmguard-{report_type}-report.json" in j_res.headers["content-disposition"]
        parsed = json.loads(j_res.text)
        assert parsed["report_type"] == report_type

        # CSV
        c_res = client.get(f"/api/reports/{report_type}/export?format=csv")
        assert c_res.status_code == 200
        assert f"llmguard-{report_type}-report.csv" in c_res.headers["content-disposition"]
        rows = list(csv.reader(io.StringIO(c_res.text)))
        assert len(rows) == 2

        # Markdown
        m_res = client.get(f"/api/reports/{report_type}/export?format=markdown")
        assert m_res.status_code == 200
        assert f"llmguard-{report_type}-report.md" in m_res.headers["content-disposition"]
        assert "# LLMGuard" in m_res.text
        assert "Platform Version" in m_res.text
