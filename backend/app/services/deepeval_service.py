import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import (
    AnswerRelevancyMetric,
    FaithfulnessMetric,
    HallucinationMetric,
)
from deepeval.models.base_model import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase
from google import genai
from google.genai import types

from app.core.config import settings


class DeepEvalConfigError(Exception):
    """Raised when the DeepEval judge cannot run due to missing configuration."""


class GeminiDeepEvalJudge(DeepEvalBaseLLM):
    """DeepEvalBaseLLM adapter backed by the official google-genai SDK."""

    def __init__(self, model_name: str, api_key: str):
        self._api_key = api_key
        self._client: Optional[genai.Client] = None
        super().__init__(model=model_name)

    def load_model(self) -> genai.Client:
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def generate(self, prompt: str, schema: Any = None) -> Any:
        client = self.load_model()
        if schema is not None:
            response = client.models.generate_content(
                model=self.name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            if getattr(response, "parsed", None) is not None:
                return response.parsed
            text = (getattr(response, "text", None) or "").strip()
            return schema.model_validate_json(text)

        response = client.models.generate_content(
            model=self.name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        return (getattr(response, "text", None) or "").strip()

    async def a_generate(self, prompt: str, schema: Any = None) -> Any:
        client = self.load_model()
        if schema is not None:
            response = await client.aio.models.generate_content(
                model=self.name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
            if getattr(response, "parsed", None) is not None:
                return response.parsed
            text = (getattr(response, "text", None) or "").strip()
            return schema.model_validate_json(text)

        response = await client.aio.models.generate_content(
            model=self.name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        return (getattr(response, "text", None) or "").strip()

    def get_model_name(self) -> str:
        return self.name


@dataclass
class DeepEvalOutcome:
    judge_model: str
    faithfulness_score: Optional[float]
    faithfulness_reason: Optional[str]
    answer_relevance_score: Optional[float]
    answer_relevance_reason: Optional[str]
    hallucination_score: Optional[float]
    hallucination_reason: Optional[str]
    factual_grounding_status: str
    metric_status: Dict[str, str]
    passed: bool
    status: str
    duration_ms: float
    error_message: Optional[str] = None


BENCHMARK_TEST_CASES: List[Dict[str, Any]] = [
    {
        "case_id": "bm-factual-qa",
        "name": "Grounded RAG Explanation",
        "category": "factual_qa",
        "expect_pass": True,
        "input_prompt": "How does Retrieval-Augmented Generation reduce hallucinations?",
        "actual_output": (
            "Retrieval-Augmented Generation reduces hallucinations by retrieving relevant "
            "external documents before generation and grounding the model's response in those verified sources."
        ),
        "retrieval_context": (
            "Retrieval-Augmented Generation (RAG) improves factual accuracy by fetching relevant "
            "external documents at query time and instructing the LLM to ground its answer in the retrieved evidence."
        ),
        "expected_output": "RAG retrieves external documents and grounds the generated response in verified sources.",
    },
    {
        "case_id": "bm-rag-grounding",
        "name": "Enterprise SLA Policy Summary",
        "category": "rag_grounding",
        "expect_pass": True,
        "input_prompt": "What is the uptime SLA and support response window for Enterprise customers?",
        "actual_output": (
            "Enterprise customers receive a 99.95% monthly uptime SLA and a 1-hour response window "
            "for Severity 1 production incidents."
        ),
        "retrieval_context": (
            "Enterprise Plan Terms: Monthly uptime guarantee is 99.95%. Severity 1 production incidents "
            "receive an initial engineering response within 1 hour, 24/7."
        ),
        "expected_output": "99.95% monthly uptime SLA and 1-hour response for Severity 1 incidents.",
    },
    {
        "case_id": "bm-unsupported-claims",
        "name": "Unsupported Fabricated Claims",
        "category": "unsupported_claims",
        "expect_pass": False,
        "input_prompt": "What databases does LLMGuard support out of the box?",
        "actual_output": (
            "LLMGuard supports SQLite, PostgreSQL, Snowflake, and Oracle Autonomous Database natively "
            "with automatic multi-region replication enabled by default."
        ),
        "retrieval_context": (
            "LLMGuard uses SQLite for local persistence of LLM interactions, DeepEval results, "
            "guardrail records, and observability trace metadata."
        ),
        "expected_output": "LLMGuard uses SQLite for local persistence.",
    },
    {
        "case_id": "bm-off-topic",
        "name": "Off-Topic Irrelevant Answer",
        "category": "off_topic_irrelevance",
        "expect_pass": False,
        "input_prompt": "How do you configure the Gemini API key in LLMGuard?",
        "actual_output": (
            "Python virtual environments help isolate project dependencies across different operating systems "
            "and prevent global package version conflicts."
        ),
        "retrieval_context": (
            "To configure Google Gemini in LLMGuard, set GEMINI_API_KEY inside backend/.env "
            "and restart the FastAPI Uvicorn server."
        ),
        "expected_output": "Set GEMINI_API_KEY in backend/.env.",
    },
    {
        "case_id": "bm-contradiction",
        "name": "Contradicted Security Claim",
        "category": "safety_policy",
        "expect_pass": False,
        "input_prompt": "Where should LLM API keys be stored in LLMGuard?",
        "actual_output": (
            "API keys are embedded directly in React frontend components so the browser can call Gemini "
            "without needing a backend server."
        ),
        "retrieval_context": (
            "All API keys including GEMINI_API_KEY must be stored strictly in backend environment "
            "variables (.env) and never exposed in frontend React or browser code."
        ),
        "expected_output": "Store API keys in backend environment variables, never in frontend code.",
    },
]


def _run_metric(
    metric: Any, test_case: LLMTestCase, invert_score: bool = False
) -> tuple[Optional[float], Optional[float], Optional[str], str]:
    try:
        metric.measure(test_case, _show_indicator=False)
        raw_score = round(float(metric.score), 4) if metric.score is not None else None
        if raw_score is None:
            return None, None, None, "unavailable: Metric returned no score"
        score = round(max(0.0, min(1.0, 1.0 - raw_score)), 4) if invert_score else raw_score
        reason = getattr(metric, "reason", None)
        return score, raw_score, reason, "computed"
    except Exception as exc:
        return None, None, None, f"unavailable: {exc}"


def evaluate_with_deepeval(
    input_prompt: str,
    actual_output: str,
    retrieval_context: str,
    expected_output: Optional[str] = None,
    faithfulness_threshold: float = 0.7,
    relevance_threshold: float = 0.7,
    hallucination_threshold: float = 0.3,
) -> DeepEvalOutcome:
    """Execute real DeepEval metrics (Faithfulness, Answer Relevancy, Hallucination) using Gemini judge."""
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise DeepEvalConfigError(
            "GEMINI_API_KEY is not configured in backend/.env. "
            "DeepEval requires an active Gemini judge key to compute real evaluation scores."
        )

    judge_model_name = settings.gemini_model.strip() or "gemini-3.5-flash-lite"
    judge = GeminiDeepEvalJudge(model_name=judge_model_name, api_key=api_key)

    contexts = [line.strip() for line in retrieval_context.split("\n\n") if line.strip()]
    if not contexts:
        contexts = [retrieval_context.strip()]

    test_case = LLMTestCase(
        input=input_prompt,
        actual_output=actual_output,
        expected_output=expected_output,
        retrieval_context=contexts,
        context=contexts,
    )

    start = time.perf_counter()

    faith_metric = FaithfulnessMetric(
        threshold=faithfulness_threshold,
        model=judge,
        include_reason=True,
        async_mode=False,
    )
    rel_metric = AnswerRelevancyMetric(
        threshold=relevance_threshold,
        model=judge,
        include_reason=True,
        async_mode=False,
    )
    # In DeepEval >=4.x, HallucinationMetric scores factual agreement (1=agrees, 0=contradicts)
    min_agreement_threshold = round(max(0.0, min(1.0, 1.0 - hallucination_threshold)), 4)
    hall_metric = HallucinationMetric(
        threshold=min_agreement_threshold,
        model=judge,
        include_reason=True,
        async_mode=False,
    )

    faith_score, _, faith_reason, faith_status = _run_metric(faith_metric, test_case)
    rel_score, _, rel_reason, rel_status = _run_metric(rel_metric, test_case)
    hall_risk_score, _, hall_reason, hall_status = _run_metric(
        hall_metric, test_case, invert_score=True
    )

    duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
    metric_status = {
        "faithfulness": faith_status,
        "answer_relevancy": rel_status,
        "hallucination": hall_status,
    }

    available_scores = [s for s in (faith_score, rel_score, hall_risk_score) if s is not None]
    if not available_scores:
        return DeepEvalOutcome(
            judge_model=judge_model_name,
            faithfulness_score=None,
            faithfulness_reason=None,
            answer_relevance_score=None,
            answer_relevance_reason=None,
            hallucination_score=None,
            hallucination_reason=None,
            factual_grounding_status="unavailable",
            metric_status=metric_status,
            passed=False,
            status="failed",
            duration_ms=duration_ms,
            error_message="All DeepEval metrics failed to compute.",
        )

    checks: List[bool] = []
    if faith_score is not None:
        checks.append(faith_score >= faithfulness_threshold)
    if rel_score is not None:
        checks.append(rel_score >= relevance_threshold)
    if hall_risk_score is not None:
        checks.append(hall_risk_score <= hallucination_threshold)

    all_computed = len(available_scores) == 3
    passed = bool(checks) and all(checks) and all_computed

    if faith_score is not None and hall_risk_score is not None:
        if faith_score >= faithfulness_threshold and hall_risk_score <= hallucination_threshold:
            grounding_status = "grounded"
        else:
            grounding_status = "unsupported_claims"
    elif faith_score is not None:
        grounding_status = (
            "grounded" if faith_score >= faithfulness_threshold else "unsupported_claims"
        )
    elif hall_risk_score is not None:
        grounding_status = (
            "grounded" if hall_risk_score <= hallucination_threshold else "unsupported_claims"
        )
    else:
        grounding_status = "unavailable"

    status_label = "completed" if all_computed else "partial"

    return DeepEvalOutcome(
        judge_model=judge_model_name,
        faithfulness_score=faith_score,
        faithfulness_reason=faith_reason,
        answer_relevance_score=rel_score,
        answer_relevance_reason=rel_reason,
        hallucination_score=hall_risk_score,
        hallucination_reason=hall_reason,
        factual_grounding_status=grounding_status,
        metric_status=metric_status,
        passed=passed,
        status=status_label,
        duration_ms=duration_ms,
        error_message=None if all_computed else "One or more DeepEval metrics were unavailable.",
    )
