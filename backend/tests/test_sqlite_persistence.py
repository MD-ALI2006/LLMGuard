from app.db.models import (
    EvaluationRecord,
    GuardrailRecord,
    LLMInteraction,
    ObservabilityTrace,
)


def test_sqlite_persistence_and_real_aggregations(client, db_session):
    interaction = LLMInteraction(
        id="int-1",
        model_name="gemini-2.5-flash",
        prompt="Explain RAG",
        sanitized_prompt="Explain RAG",
        response="RAG grounds answers in retrieved context.",
        final_response="RAG grounds answers in retrieved context.",
        status="completed",
        prompt_tokens=10,
        completion_tokens=20,
        total_tokens=30,
        latency_ms=250.0,
        trace_id="trace-1",
    )
    db_session.add(interaction)

    db_session.add(
        EvaluationRecord(
            id="eval-1",
            interaction_id="int-1",
            run_name="RAG Check",
            judge_model="gemini-2.5-flash",
            input_prompt="Explain RAG",
            actual_output="RAG grounds answers in retrieved context.",
            retrieval_context="RAG uses retrieved context.",
            faithfulness_score=0.9,
            answer_relevance_score=0.85,
            hallucination_score=0.1,
            passed=True,
            status="completed",
            duration_ms=420.0,
            trace_id="trace-1",
        )
    )

    db_session.add(
        GuardrailRecord(
            id="gr-1",
            interaction_id="int-1",
            direction="input",
            input_text="Contact me at test@example.com",
            sanitized_text="Contact me at [REDACTED_EMAIL]",
            passed=True,
            action_taken="redact",
            violations_json='[{"rule": "pii", "severity": "medium"}]',
            pii_redacted_count=1,
            latency_ms=12.5,
        )
    )

    db_session.add(
        ObservabilityTrace(
            id="obs-1",
            interaction_id="int-1",
            trace_id="trace-1",
            trace_name="playground-run",
            model_name="gemini-2.5-flash",
            status="success",
            input_guardrail_ms=12.5,
            llm_latency_ms=225.0,
            output_guardrail_ms=12.5,
            total_latency_ms=250.0,
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            langfuse_synced=True,
        )
    )
    db_session.commit()

    metrics = client.get("/api/system/metrics").json()
    assert metrics["total_requests"] == 1
    assert metrics["prompt_tokens"] == 10
    assert metrics["completion_tokens"] == 20
    assert metrics["avg_faithfulness"] == 0.9

    eval_summary = client.get("/api/evaluation/summary").json()
    assert eval_summary["total_runs"] == 1
    assert eval_summary["pass_rate"] == 100.0

    gr_summary = client.get("/api/guardrails/summary").json()
    assert gr_summary["total_checks"] == 1
    assert gr_summary["redacted_checks"] == 1
    assert gr_summary["total_pii_redacted"] == 1

    obs_summary = client.get("/api/observability/summary").json()
    assert obs_summary["total_traces"] == 1
    assert obs_summary["langfuse_synced_traces"] == 1

    safety_report = client.get("/api/reports/safety").json()
    assert len(safety_report["records"]) == 1
    assert safety_report["records"][0]["violations"][0]["rule"] == "pii"
