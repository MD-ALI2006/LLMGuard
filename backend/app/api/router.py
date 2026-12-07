from fastapi import APIRouter

from app.api.routes import (
    chat,
    evaluation,
    guardrails,
    observability,
    reports,
    system,
)

api_router = APIRouter(prefix="/api")

api_router.include_router(system.router)
api_router.include_router(chat.router)
api_router.include_router(evaluation.router)
api_router.include_router(guardrails.router)
api_router.include_router(observability.router)
api_router.include_router(reports.router)
