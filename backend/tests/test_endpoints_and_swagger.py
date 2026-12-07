from app.core.config import settings


REQUIRED_PATHS = [
    "/api/health",
    "/api/system/summary",
    "/api/system/metrics",
    "/api/chat",
    "/api/chat/history",
    "/api/evaluation/evaluate",
    "/api/evaluation/history",
    "/api/evaluation/summary",
    "/api/evaluation/benchmarks/cases",
    "/api/evaluation/benchmarks/run",
    "/api/evaluation/benchmarks/history",
    "/api/guardrails/check-input",
    "/api/guardrails/check-output",
    "/api/guardrails/history",
    "/api/guardrails/summary",
    "/api/observability/summary",
    "/api/observability/traces",
    "/api/observability/health",
    "/api/reports/system",
    "/api/reports/evaluation",
    "/api/reports/safety",
    "/api/reports/observability",
    "/api/reports/{report_type}/export",
]


def test_swagger_and_openapi_routes_present(client):
    docs_res = client.get("/docs")
    assert docs_res.status_code == 200

    schema_res = client.get("/openapi.json")
    assert schema_res.status_code == 200
    paths = schema_res.json()["paths"]

    for required in REQUIRED_PATHS:
        assert required in paths, f"Missing route in OpenAPI schema: {required}"


def test_get_endpoints_return_honest_empty_state(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["database"] == "connected"

    for path in [
        "/api/system/summary",
        "/api/system/metrics",
        "/api/chat/history",
        "/api/evaluation/history",
        "/api/evaluation/summary",
        "/api/guardrails/history",
        "/api/guardrails/summary",
        "/api/observability/summary",
        "/api/observability/traces",
        "/api/observability/health",
        "/api/reports/system",
        "/api/reports/evaluation",
        "/api/reports/safety",
        "/api/reports/observability",
    ]:
        res = client.get(path)
        assert res.status_code == 200, f"GET {path} failed: {res.text}"


def test_post_endpoints_validate_and_do_not_fake_success(client, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    # Validation checks (422)
    assert client.post("/api/chat", json={"prompt": ""}).status_code == 422
    assert (
        client.post(
            "/api/evaluation/evaluate",
            json={"input_prompt": "", "actual_output": "x"},
        ).status_code
        == 422
    )
    assert client.post("/api/guardrails/check-input", json={"text": ""}).status_code == 422
    assert client.post("/api/guardrails/check-output", json={"text": ""}).status_code == 422

    # Valid requests return 503 (never fake 200 OK) when unconfigured/pending
    chat_res = client.post("/api/chat", json={"prompt": "Hello LLMGuard"})
    assert chat_res.status_code == 503
    assert chat_res.json()["detail"]["subsystem"] == "gemini"

    eval_res = client.post(
        "/api/evaluation/evaluate",
        json={
            "run_name": "Test Eval",
            "category": "factual_qa",
            "input_prompt": "What is RAG?",
            "actual_output": "Retrieval-Augmented Generation.",
            "retrieval_context": "RAG stands for Retrieval-Augmented Generation.",
        },
    )
    assert eval_res.status_code == 503
    assert eval_res.json()["detail"]["subsystem"] == "deepeval"

    in_res = client.post("/api/guardrails/check-input", json={"text": "Hello"})
    assert in_res.status_code == 200
    assert in_res.json()["verdict"] == "ALLOW"

    out_res = client.post("/api/guardrails/check-output", json={"text": "World"})
    assert out_res.status_code == 200
    assert out_res.json()["verdict"] == "ALLOW"
