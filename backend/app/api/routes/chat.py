from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.chat import ChatHistoryResponse, ChatRequest, LLMInteractionOut
from app.schemas.common import ErrorResponse
from app.services import chat_service
from app.services.gemini_service import SUPPORTED_GEMINI_MODELS

router = APIRouter(tags=["LLM"])


@router.get(
    "/chat/models",
    response_model=List[str],
    summary="List Supported Gemini Models",
    description="Returns the configured Google Gemini models available for the AI Playground.",
)
def get_available_models() -> List[str]:
    models = list(SUPPORTED_GEMINI_MODELS)
    if settings.gemini_model and settings.gemini_model not in models:
        models.insert(0, settings.gemini_model)
    return models


@router.post(
    "/chat",
    response_model=LLMInteractionOut,
    responses={
        502: {"model": ErrorResponse, "description": "Google Gemini API call failed."},
        503: {
            "model": ErrorResponse,
            "description": "GEMINI_API_KEY is not configured in backend/.env.",
        },
    },
    summary="Execute Guarded LLM Chat",
    description="Sends multi-turn conversation to Google Gemini API and persists full request telemetry in SQLite.",
)
def post_chat(
    payload: ChatRequest, db: Session = Depends(get_db)
) -> LLMInteractionOut:
    return chat_service.execute_chat(db, payload)


@router.get(
    "/chat/history",
    response_model=ChatHistoryResponse,
    summary="Get Chat History",
    description="Retrieves persisted LLM interaction records from SQLite, optionally filtered by session_id.",
)
def get_chat_history(
    session_id: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ChatHistoryResponse:
    return chat_service.get_chat_history(
        db, session_id=session_id, limit=limit, offset=offset
    )
