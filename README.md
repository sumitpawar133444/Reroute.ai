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
7. Simulated execution and a full audit timeline

Numbers, SLA math, and constraints are Python engines. Claude (if configured) is optional reasoning, not the source of truth.

## Prerequisites

- Python 3.11+
- Node.js 20+
- pip / npm

## Local setup

```powershell
# API
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed --reset
uvicorn app.main:app --reload --port 8000
```

```powershell
# UI
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (Vite proxies `/api` to port 8000).

API docs: http://localhost:8000/docs

`.env` at the repo root holds LLM keys (`LLM_PROVIDER=anthropic` plus `ANTHROPIC_API_KEY`). The file is gitignored.

## Demo script (judging)

1. Open the Control Tower dashboard.
2. Go to **Simulation**.
3. Click **Singapore Port Closure**.
4. Confirm severity **CRITICAL**, sea cargo through Singapore, and extra cost **> $50,000**.
5. Open the incident: Air/Sea/Rail/Road table shows **why** sea/rail/road fail (SLA / closed port) and Air is selected.
6. **Approvals** → **Approve**.
7. Shipment `SHP-001` moves Sea → Air; dashboard and audit timeline update.

Repeating the same simulation is idempotent.

## Tests

```powershell
cd backend
pytest
```

## Docker

```powershell
docker compose up --build
```

API: http://localhost:8000 · UI: http://localhost:8080

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLite by default |
| `LLM_PROVIDER` | `none`, `openai`, or `anthropic` |
| `ANTHROPIC_API_KEY` | Set in `.env` only |
| `APPROVAL_COST_THRESHOLD` | HITL when extra cost is **greater than** this (default 50000) |
| `MAX_BUDGET_OVERHEAD` | Hard budget cap before escalation (default 75000) |

See `ARCHITECTURE.md` and `IMPLEMENTATION_PLAN.md`.
