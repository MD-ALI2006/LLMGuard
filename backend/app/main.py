from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, logger
from app.db.init_db import init_db
from app.services import langfuse_service


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging(settings.debug)
    logger.info("Initializing SQLite database...")
    init_db()
    logger.info("LLMGuard backend started (%s).", settings.environment)
    yield
    langfuse_service.flush_langfuse()
    logger.info("LLMGuard backend shutting down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Automated LLM Evaluation, Safety Guardrails, and Observability Telemetry API "
            "for Google Gemini, DeepEval, Guardrails AI, and Langfuse."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router)

    @app.get("/", tags=["Root"], summary="API Root")
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
