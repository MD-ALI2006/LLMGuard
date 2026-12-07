from pathlib import Path
from unittest.mock import patch


def test_cors_allows_configured_origins_and_blocks_unknown(client):
    allowed = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.options(
        "/api/health",
        headers={
            "Origin": "https://untrusted-site.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_safe_error_responses_never_leak_stack_traces_or_secrets(client):
    not_found = client.get("/api/nonexistent-endpoint")
    assert not_found.status_code == 404

    # Simulate unexpected service failure on /api/system/metrics
    with patch(
        "app.services.system_service.get_system_metrics",
        side_effect=RuntimeError("Secret internal trace sk-should-never-appear"),
    ):
        # TestClient re-raises unhandled exceptions unless raise_server_exceptions=False
        from fastapi.testclient import TestClient
        from app.main import create_app

        safe_client = TestClient(create_app(), raise_server_exceptions=False)
        res = safe_client.get("/api/system/metrics")
        assert res.status_code == 500
        body = res.json()
        assert body["error"] == "internal_server_error"
        assert "sk-should-never-appear" not in res.text
        assert "Traceback" not in res.text


def test_gitignore_and_frontend_contain_no_secrets():
    root = Path(__file__).resolve().parents[2]
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")
    for pattern in [".env", "backend/.env", ".venv/", "node_modules/", "dist/", "*.db"]:
        assert pattern in gitignore

    frontend_src = root / "frontend" / "src"
    for file_path in list(frontend_src.rglob("*.js")) + list(frontend_src.rglob("*.jsx")):
        content = file_path.read_text(encoding="utf-8")
        assert "AIza" not in content
        assert "sk-lf-" not in content
        assert "pk-lf-" not in content
        assert "LANGFUSE_SECRET_KEY" not in content
