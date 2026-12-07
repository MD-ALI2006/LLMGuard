# LLMGuard — AI Evaluation & Safety Monitoring Platform

**SkillCraft AI Engineering Internship — Task 04**

LLMGuard is a full-stack automated evaluation, bidirectional safety guardrail, and open observability platform for LLM applications powered by **Google Gemini**, **DeepEval**, **Guardrails AI**, **Langfuse Cloud**, **FastAPI**, **SQLite**, and **React + Vite**.

---

## 1. System Architecture

```text
+-------------------------------------------------------------------------+
|                        FRONTEND (React + Vite)                          |
|  Fixed Left Sidebar | Top Header (Health Status, Refresh, Swagger Docs) |
|  Modules: Overview | AI Playground | LLM Evaluation | Safety Guardrails |
|           Observability & Tracing | Reports & History                   |
+------------------------------------+------------------------------------+
                                     | REST / JSON (/api)
                                     v
+-------------------------------------------------------------------------+
|                        BACKEND (FastAPI + Uvicorn)                      |
|  Routers: system | chat | evaluation | guardrails | observability |     |
|           reports                                                       |
|                                                                         |
|  Pipeline Flow:                                                         |
|   1. Input Guardrails (Guardrails AI: Injection, Jailbreak, Toxicity,   |
|      Harmful Threats, PII/Credential Redaction)                         |
|   2. LLM Inference (Google Gemini via google-genai SDK)                 |
|   3. Output Guardrails (Guardrails AI: Toxicity, Threats, PII Redact)   |
|   4. Evaluation Engine (DeepEval: Faithfulness, Answer Relevancy,       |
|      Hallucination Risk via Gemini Judge)                               |
|   5. Open Observability (Langfuse Cloud SDK + SQLite Local Fallback)    |
+------------------------------------+------------------------------------+
                                     |
          +--------------------------+--------------------------+
          v                          v                          v
+--------------------+   +------------------------+   +-------------------+
|  SQLite Database   |   |   Google Gemini API    |   |  Langfuse Cloud   |
|  (llmguard.db)     |   |  (Chat + Eval Judge)   |   | (Traces & Scores) |
+--------------------+   +------------------------+   +-------------------+
```

---

## 2. Project Folder Structure

```text
LLMGuard/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── data/                                # Runtime SQLite DB (gitignored)
│   ├── app/
│   │   ├── main.py                          # FastAPI entry point, CORS, Swagger
│   │   ├── core/
│   │   │   ├── config.py                    # Pydantic Settings (.env)
│   │   │   ├── exceptions.py                # Safe JSON exception handlers
│   │   │   └── logging.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py                   # SQLite engine & SessionLocal
│   │   │   ├── models.py                    # 5 SQLAlchemy tables
│   │   │   └── init_db.py                   # Table init + safe migrations
│   │   ├── schemas/                         # Pydantic v2 request/response schemas
│   │   ├── services/
│   │   │   ├── gemini_service.py            # google-genai SDK client
│   │   │   ├── guardrails_engine.py         # Guardrails AI @register_validator classes
│   │   │   ├── guardrails_service.py        # Persistence & history queries
│   │   │   ├── deepeval_service.py          # DeepEval metrics + GeminiDeepEvalJudge
│   │   │   ├── evaluation_service.py        # Individual eval + Benchmark suite
│   │   │   ├── langfuse_service.py          # Langfuse 5.x SDK + auth_check()
│   │   │   ├── observability_service.py     # Trends, token breakdown, trace filter
│   │   │   ├── chat_service.py              # Bidirectional guarded chat pipeline
│   │   │   ├── reports_service.py           # System/Eval/Safety/Obs + MD/JSON/CSV export
│   │   │   └── system_service.py            # Health & real SQLite metrics
│   │   └── api/
│   │       ├── router.py
│   │       └── routes/
│   │           ├── system.py
│   │           ├── chat.py
│   │           ├── evaluation.py
│   │           ├── guardrails.py
│   │           ├── observability.py
│   │           └── reports.py
│   └── tests/
│       ├── conftest.py
│       ├── test_endpoints_and_swagger.py
│       ├── test_sqlite_persistence.py
│       ├── test_gemini_chat.py
│       ├── test_deepeval_evaluation.py
│       ├── test_guardrails_ai.py
│       ├── test_langfuse_observability.py
│       ├── test_reports_and_exports.py
│       └── test_security_and_failures.py
└── frontend/
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── postcss.config.js
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── index.css
        ├── api/
        │   ├── client.js
        │   └── llmguardApi.js
        ├── config/
        │   └── navigation.js
        ├── components/
        │   ├── common/
        │   │   ├── EmptyState.jsx
        │   │   ├── ErrorState.jsx
        │   │   ├── LoadingState.jsx
        │   │   ├── MetricCard.jsx
        │   │   └── StatusBadge.jsx
        │   └── layout/
        │       ├── DashboardLayout.jsx
        │       ├── Navbar.jsx
        │       └── Sidebar.jsx
        └── pages/
            ├── OverviewPage.jsx
            ├── PlaygroundPage.jsx
            ├── EvaluationPage.jsx
            ├── GuardrailsPage.jsx
            ├── ObservabilityPage.jsx
            └── ReportsPage.jsx
```

---

## 3. Installation & Environment Configuration

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm 10+

### Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` with your credentials (never commit `backend/.env`):

```env
APP_NAME=LLMGuard API
APP_VERSION=0.2.0
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DATABASE_URL=sqlite:///./data/llmguard.db

GEMINI_API_KEY=your_google_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite

LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

### Frontend Setup
```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

---

## 4. Running the Application

Start the FastAPI backend (`http://127.0.0.1:8000`):
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the React + Vite frontend (`http://127.0.0.1:5173`):
```powershell
cd frontend
npm run dev
```

- **Frontend UI:** `http://127.0.0.1:5173`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

---

## 5. API Documentation Summary

| Group | Endpoints |
| :--- | :--- |
| **System** | `GET /api/health`, `GET /api/system/summary`, `GET /api/system/metrics` |
| **LLM Playground** | `GET /api/chat/models`, `POST /api/chat`, `GET /api/chat/history` |
| **Evaluation (DeepEval)** | `POST /api/evaluation/evaluate`, `GET /api/evaluation/history`, `GET /api/evaluation/summary`, `GET /api/evaluation/benchmarks/cases`, `POST /api/evaluation/benchmarks/run`, `GET /api/evaluation/benchmarks/history` |
| **Guardrails AI** | `POST /api/guardrails/check-input`, `POST /api/guardrails/check-output`, `GET /api/guardrails/history`, `GET /api/guardrails/summary` |
| **Observability (Langfuse)** | `GET /api/observability/summary`, `GET /api/observability/traces`, `GET /api/observability/health` |
| **Reports & Exports** | `GET /api/reports/system`, `GET /api/reports/evaluation`, `GET /api/reports/safety`, `GET /api/reports/observability`, `GET /api/reports/{report_type}/export?format=markdown\|json\|csv` |

---

## 6. Testing

Run the full backend test suite:
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Run the frontend production build check:
```powershell
cd frontend
npm run build
```

---

## 7. SkillCraft Task 04 Requirement Mapping

| Requirement | Implementation |
| :--- | :--- |
| **LLM Evaluation (DeepEval)** | `GeminiDeepEvalJudge` + `FaithfulnessMetric`, `AnswerRelevancyMetric`, `HallucinationMetric` (factual agreement & hallucination risk), Individual Evaluation, Benchmark Suite, History & Playground shortcut. |
| **Safety Guardrails (Guardrails AI)** | Registered `@register_validator` validators (`prompt_injection`, `jailbreak`, `toxicity`, `harmful_threat`, `pii_credential_redactor` with `OnFailAction.FIX`) enforced bidirectionally before/after Gemini calls and testable standalone. |
| **Open Observability (Langfuse + Gemini)** | `Langfuse` SDK v5 (`auth_check()`, nested `span`/`guardrail`/`generation`/`evaluator` observations, `create_score()`), latency & token tracking, plus automatic SQLite local fallback. |
| **Reporting & Persistence** | 5 SQLite tables, 4 real database-backed reports (System, Evaluation, Safety, Observability), and Markdown/JSON/CSV copy & download exports. |
