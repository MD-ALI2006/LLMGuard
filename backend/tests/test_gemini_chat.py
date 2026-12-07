from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.db.models import LLMInteraction, ObservabilityTrace


def _fake_gemini_response(text: str, prompt_tokens: int = 12, completion_tokens: int = 24):
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=completion_tokens,
            total_token_count=prompt_tokens + completion_tokens,
        ),
    )


def test_chat_models_endpoint(client):
    res = client.get("/api/chat/models")
    assert res.status_code == 200
    models = res.json()
    assert "gemini-3.5-flash-lite" in models


def test_empty_and_whitespace_chat_input_rejected(client):
    assert client.post("/api/chat", json={"prompt": ""}).status_code == 422
    assert client.post("/api/chat", json={"prompt": "   \n\t  "}).status_code == 422


def test_normal_and_multiturn_gemini_chat_persisted(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key-not-real")

    mock_models = MagicMock()
    mock_models.generate_content.side_effect = [
        _fake_gemini_response("RAG stands for Retrieval-Augmented Generation.", 14, 10),
        _fake_gemini_response("Yes, RAG reduces hallucinations using retrieved facts.", 30, 12),
    ]
    mock_client = MagicMock(models=mock_models)

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        # Turn 1
        res1 = client.post(
            "/api/chat",
            json={
                "prompt": "What is RAG?",
                "session_id": "session-abc",
                "model": "gemini-2.5-flash",
                "context": "RAG grounds LLM outputs in retrieved documents.",
            },
        )
        assert res1.status_code == 200
        body1 = res1.json()
        assert body1["status"] == "completed"
        assert body1["prompt_tokens"] == 14
        assert body1["completion_tokens"] == 10
        assert body1["total_tokens"] == 24
        assert body1["trace_id"]
        assert body1["session_id"] == "session-abc"

        # Turn 2 (multi-turn context via session_id + explicit history)
        res2 = client.post(
            "/api/chat",
            json={
                "prompt": "Does it reduce hallucinations?",
                "session_id": "session-abc",
                "history": [
                    {"role": "user", "content": "What is RAG?"},
                    {
                        "role": "assistant",
                        "content": "RAG stands for Retrieval-Augmented Generation.",
                    },
                ],
            },
        )
        assert res2.status_code == 200
        body2 = res2.json()
        assert body2["status"] == "completed"

        # Verify Gemini SDK received 3 Content items (user, model, user) on turn 2
        second_call_kwargs = mock_models.generate_content.call_args_list[1].kwargs
        assert len(second_call_kwargs["contents"]) == 3
        assert second_call_kwargs["contents"][0].role == "user"
        assert second_call_kwargs["contents"][1].role == "model"
        assert second_call_kwargs["contents"][2].role == "user"

    # Verify DB persistence for both turns and observability traces
    interactions = db_session.query(LLMInteraction).all()
    assert len(interactions) == 2
    traces = db_session.query(ObservabilityTrace).all()
    assert len(traces) == 2

    # Session history filter & new session clearing isolation
    hist_abc = client.get("/api/chat/history?session_id=session-abc").json()
    assert hist_abc["total"] == 2
    hist_cleared = client.get("/api/chat/history?session_id=session-new").json()
    assert hist_cleared["total"] == 0


def test_gemini_api_error_and_missing_key_persisted(client, db_session, monkeypatch):
    # Case 1: Missing API key
    monkeypatch.setattr(settings, "gemini_api_key", "")
    res_missing = client.post(
        "/api/chat", json={"prompt": "Hello", "session_id": "err-sess"}
    )
    assert res_missing.status_code == 503
    assert res_missing.json()["detail"]["subsystem"] == "gemini"

    # Case 2: Gemini SDK raises runtime error
    monkeypatch.setattr(settings, "gemini_api_key", "test-key-not-real")
    mock_models = MagicMock()
    mock_models.generate_content.side_effect = RuntimeError("Quota exceeded")
    mock_client = MagicMock(models=mock_models)

    with patch("app.services.gemini_service.genai.Client", return_value=mock_client):
        res_err = client.post(
            "/api/chat", json={"prompt": "Hello again", "session_id": "err-sess"}
        )
        assert res_err.status_code == 502
        assert "Quota exceeded" in res_err.json()["detail"]["message"]

    failed_rows = (
        db_session.query(LLMInteraction)
        .filter(LLMInteraction.session_id == "err-sess")
        .all()
    )
    assert len(failed_rows) == 2
    assert all(row.status == "error" and row.error_message for row in failed_rows)
