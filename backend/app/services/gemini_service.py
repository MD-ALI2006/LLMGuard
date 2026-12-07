import time
from dataclasses import dataclass
from typing import List, Optional

from google import genai
from google.genai import types

from app.core.config import settings
from app.schemas.chat import ChatMessageTurn


SUPPORTED_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-2.5-pro",
]


class GeminiConfigError(Exception):
    """Raised when GEMINI_API_KEY is missing or unconfigured."""


class GeminiAPIError(Exception):
    """Raised when the Google Gemini API call fails."""


@dataclass
class GeminiGenerationResult:
    text: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float


def _build_contents(
    prompt: str,
    history: List[ChatMessageTurn],
    context: Optional[str] = None,
) -> List[types.Content]:
    contents: List[types.Content] = []
    for turn in history:
        gemini_role = "model" if turn.role == "assistant" else "user"
        contents.append(
            types.Content(
                role=gemini_role,
                parts=[types.Part.from_text(text=turn.content)],
            )
        )

    user_message = prompt
    if context and context.strip():
        user_message = (
            f"Reference Context:\n{context.strip()}\n\nUser Question:\n{prompt}"
        )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)],
        )
    )
    return contents


def generate_chat_response(
    prompt: str,
    history: Optional[List[ChatMessageTurn]] = None,
    model: Optional[str] = None,
    system_prompt: Optional[str] = None,
    context: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> GeminiGenerationResult:
    """Invoke Google Gemini API via the official google-genai SDK."""
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Set a valid Google Gemini API key to enable live AI generation."
        )

    target_model = (model or settings.gemini_model).strip() or settings.gemini_model
    contents = _build_contents(prompt=prompt, history=history or [], context=context)

    config_kwargs = {
        "temperature": temperature,
        "max_output_tokens": max_tokens,
    }
    if system_prompt and system_prompt.strip():
        config_kwargs["system_instruction"] = system_prompt.strip()

    config = types.GenerateContentConfig(**config_kwargs)

    start = time.perf_counter()
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=target_model,
            contents=contents,
            config=config,
        )
    except Exception as exc:
        raise GeminiAPIError(f"Google Gemini API request failed: {exc}") from exc

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    response_text = (getattr(response, "text", None) or "").strip()
    if not response_text:
        raise GeminiAPIError(
            "Google Gemini API returned an empty response (possibly filtered or truncated)."
        )

    usage = getattr(response, "usage_metadata", None)
    prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
    completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
    total_tokens = int(
        getattr(usage, "total_token_count", 0) or (prompt_tokens + completion_tokens)
    )

    return GeminiGenerationResult(
        text=response_text,
        model_name=target_model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        latency_ms=latency_ms,
    )
