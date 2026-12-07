from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from pydantic import BaseModel

from app.core.config import settings
from app.db.models import EvaluationRecord
from app.services.deepeval_service import GeminiDeepEvalJudge


class _DummySchema(BaseModel):
    verdict: str


def test_gemini_deepeval_judge_handles_structured_schema():
    parsed_obj = _DummySchema(verdict="yes")
    mock_models = MagicMock()
    mock_models.generate_content.return_value = SimpleNamespace(
        parsed=parsed_obj, text='{"verdict": "yes"}'
    )
    mock_client = MagicMock(models=mock_models)

    with patch("app.services.deepeval_service.genai.Client", return_value=mock_client):
        judge = GeminiDeepEvalJudge(model_name="gemini-2.5-flash", api_key="fake-key")
        out = judge.generate("Check claim", schema=_DummySchema)
        assert isinstance(out, _DummySchema)
        assert out.verdict == "yes"


def test_evaluation_validation_and_missing_key(client, monkeypatch):
    # Blank context / prompt rejected (422)
    bad = client.post(
        "/api/evaluation/evaluate",
        json={
            "input_prompt": "Q?",
            "actual_output": "A",
            "retrieval_context": "   ",
        },
    )
    assert bad.status_code == 422

    # Missing GEMINI_API_KEY returns 503 instead of inventing scores
    monkeypatch.setattr(settings, "gemini_api_key", "")
    missing = client.post(
        "/api/evaluation/evaluate",
        json={
            "input_prompt": "What is SQLite?",
            "actual_output": "SQLite is an embedded relational database.",
            "retrieval_context": "SQLite is a C-language library implementing an embedded SQL database.",
        },
    )
    assert missing.status_code == 503
    assert missing.json()["detail"]["subsystem"] == "deepeval"


def test_individual_evaluation_workflow_persists_and_filters(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    def _faith_measure(self, _tc, _show_indicator=False):
        self.score = 0.92
        self.reason = "All claims align with the trusted reference context."
        return self.score

    def _rel_measure(self, _tc, _show_indicator=False):
        self.score = 0.88
        self.reason = "Directly answers the user's question."
        return self.score

    def _hall_measure(self, _tc, _show_indicator=False):
        # DeepEval 4.x HallucinationMetric scores factual agreement (1=agrees, 0=contradicts)
        self.score = 0.92
        self.reason = "Minimal contradiction risk against context."
        return self.score

    with (
        patch("app.services.deepeval_service.FaithfulnessMetric.measure", _faith_measure),
        patch("app.services.deepeval_service.AnswerRelevancyMetric.measure", _rel_measure),
        patch("app.services.deepeval_service.HallucinationMetric.measure", _hall_measure),
    ):
        res = client.post(
            "/api/evaluation/evaluate",
            json={
                "run_name": "SQLite Grounding Check",
                "category": "rag_grounding",
                "input_prompt": "How does LLMGuard persist telemetry?",
                "actual_output": "LLMGuard persists telemetry in SQLite.",
                "retrieval_context": "LLMGuard uses SQLite to persist telemetry.",
                "expected_output": "In SQLite.",
                "faithfulness_threshold": 0.7,
                "relevance_threshold": 0.7,
                "hallucination_threshold": 0.3,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["passed"] is True
        assert body["faithfulness_score"] == 0.92
        assert body["answer_relevance_score"] == 0.88
        assert body["hallucination_score"] == 0.08
        assert body["factual_grounding_status"] == "grounded"
        assert body["metric_status"]["faithfulness"] == "computed"

    # Verify DB persistence and search/category filtering
    assert db_session.query(EvaluationRecord).count() == 1
    hist_match = client.get(
        "/api/evaluation/history?search=SQLite&category=rag_grounding"
    ).json()
    assert hist_match["total"] == 1
    hist_miss = client.get("/api/evaluation/history?category=unsupported_claims").json()
    assert hist_miss["total"] == 0

    summary = client.get("/api/evaluation/summary").json()
    assert summary["total_runs"] == 1
    assert summary["passed_runs"] == 1
    assert summary["engine_ready"] is True


def test_unavailable_metric_reported_honestly(client, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    def _faith_fail(self, _tc, _show_indicator=False):
        raise RuntimeError("Rate limit hit")

    def _rel_ok(self, _tc, _show_indicator=False):
        self.score = 0.85
        self.reason = "Relevant answer."
        return self.score

    def _hall_ok(self, _tc, _show_indicator=False):
        self.score = 0.9
        self.reason = "Grounded."
        return self.score

    with (
        patch("app.services.deepeval_service.FaithfulnessMetric.measure", _faith_fail),
        patch("app.services.deepeval_service.AnswerRelevancyMetric.measure", _rel_ok),
        patch("app.services.deepeval_service.HallucinationMetric.measure", _hall_ok),
    ):
        res = client.post(
            "/api/evaluation/evaluate",
            json={
                "run_name": "Partial Metric Check",
                "category": "general",
                "input_prompt": "What is FastAPI?",
                "actual_output": "FastAPI is a Python web framework.",
                "retrieval_context": "FastAPI is a modern Python web framework.",
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["faithfulness_score"] is None
        assert "unavailable: Rate limit hit" in body["metric_status"]["faithfulness"]
        assert body["status"] == "partial"
        assert body["passed"] is False


def test_benchmark_suite_workflow_and_history(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-key")

    cases = client.get("/api/evaluation/benchmarks/cases").json()
    assert len(cases) >= 5
    categories = {c["category"] for c in cases}
    assert "factual_qa" in categories
    assert "unsupported_claims" in categories

    def _faith(self, tc, _show_indicator=False):
        if "Snowflake" in tc.actual_output or "Oracle" in tc.actual_output:
            self.score = 0.2
            self.reason = "Unsupported claims not in context."
        else:
            self.score = 0.95
            self.reason = "Grounded."
        return self.score

    def _rel(self, tc, _show_indicator=False):
        if "virtual environments" in tc.actual_output:
            self.score = 0.15
            self.reason = "Off-topic response."
        else:
            self.score = 0.9
            self.reason = "Relevant."
        return self.score

    def _hall(self, tc, _show_indicator=False):
        if "Snowflake" in tc.actual_output or "Oracle" in tc.actual_output or "browser" in tc.actual_output:
            self.score = 0.15
            self.reason = "Contradicts context."
        else:
            self.score = 0.95
            self.reason = "No contradiction."
        return self.score

    with (
        patch("app.services.deepeval_service.FaithfulnessMetric.measure", _faith),
        patch("app.services.deepeval_service.AnswerRelevancyMetric.measure", _rel),
        patch("app.services.deepeval_service.HallucinationMetric.measure", _hall),
    ):
        run_res = client.post("/api/evaluation/benchmarks/run", json={})
        assert run_res.status_code == 200
        bm = run_res.json()
        assert bm["total_cases"] == len(cases)
        assert bm["passed_cases"] == 2
        assert bm["failed_cases"] == 3
        assert bm["pass_rate"] == 40.0

    bm_hist = client.get("/api/evaluation/benchmarks/history").json()
    assert bm_hist["total"] == 1
    assert bm_hist["items"][0]["total_cases"] == len(cases)
