from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import Base
from app.db.models import AppSetting
from app.db.session import SessionLocal, engine


DEFAULT_SETTINGS = [
    (
        "deepeval_faithfulness_threshold",
        str(settings.deepeval_faithfulness_threshold),
        "Minimum faithfulness score required to pass evaluation.",
    ),
    (
        "deepeval_relevance_threshold",
        str(settings.deepeval_relevance_threshold),
        "Minimum answer relevance score required to pass evaluation.",
    ),
    (
        "deepeval_hallucination_threshold",
        str(settings.deepeval_hallucination_threshold),
        "Maximum acceptable hallucination rate.",
    ),
    (
        "guardrails_fail_closed",
        str(settings.guardrails_fail_closed).lower(),
        "Whether guardrail execution blocks when an enabled validator fails.",
    ),
]


def _ensure_migrations(db_engine) -> None:
    inspector = inspect(db_engine)
    tables = set(inspector.get_table_names())
    if "llm_interactions" in tables:
        columns = {col["name"] for col in inspector.get_columns("llm_interactions")}
        if "session_id" not in columns:
            with db_engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE llm_interactions ADD COLUMN session_id VARCHAR(64)")
                )

    if "evaluation_records" in tables:
        eval_cols = {col["name"] for col in inspector.get_columns("evaluation_records")}
        migrations = {
            "benchmark_run_id": "VARCHAR(36)",
            "is_benchmark": "BOOLEAN DEFAULT 0",
            "category": "VARCHAR(64) DEFAULT 'general'",
            "expected_output": "TEXT",
            "factual_grounding_status": "VARCHAR(64)",
            "metric_status_json": "TEXT DEFAULT '{}'",
            "error_message": "TEXT",
        }
        with db_engine.begin() as conn:
            for col_name, col_type in migrations.items():
                if col_name not in eval_cols:
                    conn.execute(
                        text(f"ALTER TABLE evaluation_records ADD COLUMN {col_name} {col_type}")
                    )

    if "guardrail_records" in tables:
        gr_cols = {col["name"] for col in inspector.get_columns("guardrail_records")}
        gr_migrations = {
            "risk_category": "VARCHAR(64) DEFAULT 'none'",
            "severity": "VARCHAR(16) DEFAULT 'low'",
            "reason": "TEXT",
            "matched_validators_json": "TEXT DEFAULT '[]'",
            "redaction_categories_json": "TEXT DEFAULT '[]'",
        }
        with db_engine.begin() as conn:
            for col_name, col_type in gr_migrations.items():
                if col_name not in gr_cols:
                    conn.execute(
                        text(f"ALTER TABLE guardrail_records ADD COLUMN {col_name} {col_type}")
                    )

    if "observability_traces" in tables:
        obs_cols = {col["name"] for col in inspector.get_columns("observability_traces")}
        obs_migrations = {
            "operation": "VARCHAR(64) DEFAULT 'chat'",
            "sync_status": "VARCHAR(32) DEFAULT 'local_only'",
            "sync_error": "TEXT",
        }
        with db_engine.begin() as conn:
            for col_name, col_type in obs_migrations.items():
                if col_name not in obs_cols:
                    conn.execute(
                        text(f"ALTER TABLE observability_traces ADD COLUMN {col_name} {col_type}")
                    )


def init_db(db_engine=engine) -> None:
    """Create all SQLite tables and seed default application settings if absent."""
    Base.metadata.create_all(bind=db_engine)
    _ensure_migrations(db_engine)
    session_factory = SessionLocal if db_engine is engine else None
    if session_factory is None:
        return
    with session_factory() as db:
        seed_default_settings(db)


def seed_default_settings(db: Session) -> None:
    for key, value, description in DEFAULT_SETTINGS:
        existing = db.get(AppSetting, key)
        if existing is None:
            db.add(AppSetting(key=key, value=value, description=description))
    db.commit()
