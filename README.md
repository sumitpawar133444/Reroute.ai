# Reroute.ai

Reroute detects the disruption, understands the impact, finds the best way around it, checks whether the solution is safe and feasible, and acts — while keeping humans in control of high-risk decisions.

## What you get

An **AI Supply Chain Control Tower**:

1. Simulate a disruption (Singapore port closure is the headline demo)
2. Deterministic severity + impact analysis
3. Air / Sea / Rail / Road alternatives with constraint reasons
4. Inventory reallocation when a warehouse/supplier is down
5. Automatic stop when extra cost is **greater than $50,000** or risk is HIGH/CRITICAL
6. Coordinator approve / reject (reject re-plans)
7. Simulated execution and a full audit trail
8. Roles exist (AUTH_REQUIRED=false for judging). Org HITL policy, sandbox connectors above WMS/TMS

This is an **AI disruption control tower for an enterprise shipper** (Helios Brands). It does not replace WMS, TMS, ERP, or carrier systems.

Beachhead corridor: **Asia → Singapore → Middle East / Europe** (Singapore, Shanghai, Mumbai, Dubai, Colombo, Rotterdam, Frankfurt).

## Prerequisites

- Python 3.11+
- Node.js 20+
- pip / npm

## Backend Environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed --reset
uvicorn app.main:app --reload --port 8000
```

## Creating migrations after model changes

After changing a SQLAlchemy model, generate and review a migration:

```powershell
cd backend
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic revision --autogenerate -m "describe the change"
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic upgrade head
```

## Frontend Environment

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173> (Vite proxies `/api` to port 8000).

API docs: <http://localhost:8000/docs>

`.env` files at the repo root or in `backend/` are gitignored. Put `DATABASE_URL` and any LLM configuration (`LLM_PROVIDER=anthropic` plus `ANTHROPIC_API_KEY`) there.

## Demo script (judging)

`AUTH_REQUIRED=false` — open <http://localhost:5173> and the planner desk loads as the control-tower lead. No password.

1. Confirm the corridor **Asia → Singapore → Middle East / Europe** and 90-day delivered volume on the dashboard.
2. Go to **Simulation**.
3. Click **Singapore Port Closure**.
4. Confirm severity **CRITICAL**, sea cargo through Singapore, and extra cost **> $50,000**.
5. Open the incident: Air/Sea/Rail/Road table shows **why** sea/rail/road fail (SLA / closed port) and Air is selected.
6. **Approvals** → **Approve**.
7. Shipment `SHP-001` moves Sea → Air; dashboard, **Network**, and **Connectors** update (sandbox pulse).

Repeating the same simulation is idempotent. Use **Switch user** only if you want to demo viewer vs coordinator.

## Tests

```powershell
cd backend
pytest
```

## Docker

```powershell
docker compose up --build
```

API: <http://localhost:8000> · UI: <http://localhost:8080>

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Postgres in the shared demo `.env`; SQLite for local pytest |
| `DATA_SOURCE` | `synthetic` now; `csv` / `api` / `stream` are stubbed ingest ports |
| `LLM_PROVIDER` | `none`, `openai`, or `anthropic` |
| `ANTHROPIC_API_KEY` | Set in `.env` only |
| `APPROVAL_COST_THRESHOLD` | HITL when extra cost is **greater than** this (default 50000) |
| `MAX_BUDGET_OVERHEAD` | Hard budget cap before escalation (default 75000) |
| `AUTH_REQUIRED` | `false` allows anonymous API calls as the demo coordinator; `true` requires JWT |
| `JWT_SECRET` | Sign tokens (change before any shared environment) |
| `DEMO_PASSWORD` | Seeded users: admin / coordinator / analyst / viewer `@reroute.ai` |
| `VITE_API_BASE_URL` | Frontend only. Empty locally; Render API origin on Vercel |
| `SEED_ON_START` | `true` on Render so the first boot seeds demo data |
| `CORS_ORIGINS` | Comma-separated browser origins allowed to call the API |
| `CORS_ORIGIN_REGEX` | Extra origin pattern (default allows `*.vercel.app`) |

## Deploy (Vercel + Render)

Frontend on Vercel, API on Render. Step-by-step: **[DEPLOY.md](DEPLOY.md)**.

See `ARCHITECTURE.md` and `IMPLEMENTATION_PLAN.md`.
