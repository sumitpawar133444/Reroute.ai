# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository map

Reroute.ai is a supply-chain disruption control tower. The frontend is a React/Vite SPA and the backend is a FastAPI service backed by SQLAlchemy models. The core business workflow is:

```text
React UI -> typed fetch client -> FastAPI routers
        -> service/pipeline facade
        -> deterministic engines and typed tools
        -> SQLAlchemy transaction
        -> approval gate / simulated execution / audit
```

- `backend/app/main.py` creates the FastAPI app, registers routers, exposes health/readiness endpoints, and bootstraps SQLite only for local/test use. PostgreSQL schema changes must be applied with Alembic before starting the API.
- `backend/app/api/` is the HTTP layer. Keep domain calculations out of routers; route work through the service/pipeline layer.
- `backend/app/services/` contains application-facing facades and read/query services. `IncidentProcessor` is the shared disruption workflow used by API and agent paths. The read-only chat service resolves a tenant-scoped fact set before an optional LLM response.
- `backend/app/engines/` contains deterministic business truth: severity, impact, routing, constraints, optimization, inventory, approval, and execution. The LLM may narrate or orchestrate, but must not calculate financial, SLA, capacity, or risk values.
- `backend/app/agents/` and `backend/app/tools/` provide optional LangGraph/LLM orchestration and typed adapters around the deterministic engines. The fallback path must remain usable without an LLM.
- `backend/app/models/` contains SQLAlchemy 2.x entities/enums and `Base`; `backend/app/schemas/` contains Pydantic API/tool DTOs. Organization-scoped queries must filter by the authenticated user's `org_id`.
- `backend/alembic/` is the PostgreSQL schema authority. Import `app.models` in Alembic so all mapped tables are registered before autogeneration. Review generated migrations, especially data backfills and non-null columns.
- `backend/data/dump/` contains JSON exports. `backend/data/` also contains supplemental `routes.json`, `shipments.json`, `users.json`, and `warehouses.json` used by the full dump workflow.
- `frontend/src/App.tsx` owns the SPA view/navigation and page state; `frontend/src/api.ts` is the typed API boundary and token handling. Keep frontend DTOs synchronized with backend response schemas.

## Common commands

Commands below assume PowerShell from the indicated directory and the repository virtual environment at `..\.venv` when working from `backend/`.

### Backend

```powershell
cd backend
uv pip install --python ..\.venv\Scripts\python.exe -r requirements-dev.txt
uv run --python ..\.venv\Scripts\python.exe -- python -m app.seed --reset
uvicorn app.main:app --reload --port 8000
```

Run Python linting and all backend tests:

```powershell
cd backend
uv run --python ..\.venv\Scripts\python.exe -- ruff check app tests
uv run --python ..\.venv\Scripts\python.exe -- pylint app
uv run --python ..\.venv\Scripts\python.exe -- pytest
```

Run one file, one test, or the full test suite with concise output:

```powershell
pytest tests/test_impact.py -q
pytest tests/test_impact.py::test_severity_medium_and_low -q
pytest -q
```

### PostgreSQL and Alembic

`DATABASE_URL` may use the SQLAlchemy form `postgresql+psycopg://...`. Alembic reads the same environment/configuration value. From `backend/`:

```powershell
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic current
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic upgrade head
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic revision --autogenerate -m "describe the change"
```

Do not use `Base.metadata.create_all()` as a PostgreSQL migration mechanism. For an existing unmanaged database, stop the API, reset the `public` schema as documented in `README.md`, run `alembic upgrade head`, then import the dump. For a database already tracked by Alembic, `alembic downgrade base` followed by `alembic upgrade head` is the normal reset path.

### Frontend and Docker

```powershell
cd frontend
npm install
npm run dev
npm run build       # TypeScript check plus Vite production build
npm run preview

cd ..
docker compose up --build
```

There is currently no frontend lint script. Do not document or depend on a nonexistent `npm run lint` command.

The normal demo runs the API on port `8000` and the Vite UI on `5173` (Docker exposes the UI on `8080`). The primary scenario is Singapore Port Closure: deterministic impact/routing should produce `CRITICAL` severity and a high-cost action that waits for approval.

## Engineering rules

- Preserve the separation between deterministic engines and LLM behavior. Any new numeric or feasibility rule belongs in an engine and needs focused tests.
- Keep API routers thin and use typed Pydantic request/response models. The frontend should call the shared `api()` wrapper rather than issuing ad hoc fetches.
- Preserve organization/tenant boundaries in every data query, especially chat, notifications, dashboard, and list/detail endpoints. Read-only chat must remain read-only and bounded; action-like or prompt-injection requests are rejected before any LLM call.
- Enforce the HITL rule exactly: `additional_cost > 50000` or risk `HIGH`/`CRITICAL` requires approval. Exactly `$50,000` does not trigger cost-based approval.
- All execution mutations and audit writes should remain transactional and idempotent. Re-check approval gates in the execution layer, not only in the UI or agent.
- Add or update Alembic migrations whenever SQLAlchemy models change. A migration must match the current model metadata and handle existing data before adding non-null foreign keys or organization scope.
- Keep stable demo IDs and deterministic seed/scenario behavior. Do not replace the hand-authored Singapore port-closure fixtures with random data.
- Use the existing Python style: type annotations, SQLAlchemy `Mapped[...]`/`mapped_column`, Pydantic v2 models, and project-local exception/error codes. Avoid introducing a second ORM or validation layer.

## Verification and security gates

These checks are required before declaring a task complete. Run the narrowest relevant checks first, then the complete backend suite and frontend build when contracts or UI code are affected. For database changes, validate Alembic upgrade/downgrade against a disposable database; never run destructive resets against a shared database unintentionally.

### Static quality checks

```powershell
# backend
cd backend
uv run --python ..\.venv\Scripts\python.exe -- ruff check app tests
uv run --python ..\.venv\Scripts\python.exe -- pylint app
uv run --python ..\.venv\Scripts\python.exe -- pytest

# frontend (current source is TypeScript/TSX)
cd ..rontend
npm run build

# JSLint for JavaScript files; do not silently skip it when .js files are changed
npx --yes jslint src/**/*.js
```

The current frontend is TypeScript/TSX, which classic JSLint does not fully understand; `npm run build` is the current type/syntax gate. If JavaScript files are added or changed, run JSLint on those files and configure a TypeScript-capable linter rather than pretending JSLint validates TSX.

### OWASP and dependency security checks

Run all applicable checks and treat HIGH/CRITICAL findings as release blockers until fixed or explicitly reviewed:

```powershell
# from backend
uv run --python ..\.venv\Scripts\python.exe -- bandit -r app -ll
uv run --python ..\.venv\Scripts\python.exe -- pip-audit -r requirements.txt

# from repository root; Semgrep's OWASP rules cover Python and frontend sources
uvx semgrep --config p/owasp-top-ten --error backend/app frontend/src

# from frontend
npm audit --audit-level=high
```

For runtime/API changes, run an OWASP ZAP baseline scan against a locally running disposable instance:

```powershell
docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://host.docker.internal:8000 -r zap-report.html
```

Also inspect changed endpoints for authentication and `org_id` scoping, changed SQL for injection-prone identifier/value interpolation, migrations for destructive operations, CORS/security headers, prompt-injection boundaries, and logs for credentials or sensitive payloads. Record durable discoveries and fixes in `learnings.md`.

## Session memory

At the beginning of a task, read `learnings.md` if it exists. After resolving a non-obvious repository-specific problem, append a short entry with the symptom, root cause, fix, and verification command. Keep it factual and deduplicated; do not store credentials, tokens, or full environment values.
