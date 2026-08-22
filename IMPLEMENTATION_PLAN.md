# Implementation Plan — Supply Chain Disruption Control Agent

**Project:** Reroute.ai  
**Branch at analysis:** `sumit-test`  
**Remote:** `https://github.com/sumitpawar133444/Reroute.ai.git`  
**Date:** 2026-08-22  
**Phase status:** Phases 1–10 complete for the hackathon MVP (engines, HITL, Control Tower UI, tests, Docker).

---

## 1. Inspection summary

The repository was inspected before any application code was written.

### 1.1 Current contents

| Path | Status |
| --- | --- |
| `README.md` | Present. Two-line product statement only. |
| `.gitignore` | Missing |
| `.env.example` | Missing |
| `package.json` / `pyproject.toml` / `requirements.txt` | Missing |
| Frontend source | Missing |
| Backend source | Missing |
| Docker / compose | Missing |
| Database schema / migrations | Missing |
| Tests | Missing |
| Auth | Missing |
| LLM / agent integration | Missing |

Git history contains a single commit (`944f0b7`) cloned from `origin/main` and checked out as `sumit-test`. There is no application tree beyond the README.

**Conclusion:** this is a greenfield hackathon project. The product intent in the README matches the problem statement. There is nothing to migrate, replace, or duplicate. Implementation should add a complete stack rather than retrofit an existing one.

### 1.2 Current technology stack

None. No runtime, framework, database, or UI exists.

### 1.3 Current entry points / how the app is started

None. There is no `main.py`, `package.json` script, Docker service, or documented start command.

### 1.4 Environment / configuration

None. No secrets management, no LLM provider config, no database URL.

---

## 2. Existing architecture

```text
README.md  (product intent only)
     │
     └── no runtime, no API, no UI, no data layer
```

The README already frames the correct product:

> Reroute detects the disruption, understands the impact, finds the best way around it, checks whether the solution is safe and feasible, and acts — while keeping humans in control of high-risk decisions.

That statement becomes the Control Tower product, not a chatbot.

---

## 3. Existing components

| Layer | Exists? | Notes |
| --- | --- | --- |
| Frontend | No | Must be created |
| Backend / APIs | No | Must be created |
| Database | No | Must be created |
| Authentication | No | Not required for MVP demo. Optional later. |
| Environment config | No | Must be created |
| Docker | No | Must be created |
| LLM integration | No | Must be created, optional at runtime |
| Agent framework | No | Must be created |
| UI components | No | Must be created |
| Seed data | No | Must be created |
| Tests | No | Must be created |

---

## 4. What can be reused

| Asset | Reuse plan |
| --- | --- |
| Product name **Reroute.ai** | Keep as the Control Tower brand |
| README positioning | Expand into full setup + demo instructions; do not rewrite the product thesis |
| Git remote / `sumit-test` branch | Continue implementation on this branch |
| Problem statement in this prompt | Treat as the functional spec |

There is no existing FastAPI app, React app, ORM model, or agent graph to reuse.

---

## 5. What needs to be added

A complete modular system:

1. **Backend** — FastAPI, Pydantic, SQLAlchemy, structured logging
2. **Database** — SQLite for local/demo; PostgreSQL via `DATABASE_URL` when provided
3. **Domain models + seed data** — realistic network that produces the Singapore Port Closure demo
4. **Deterministic engines** — severity, impact, routing, constraints, scoring, inventory, execution, approval threshold
5. **Agent layer** — LangGraph orchestrator + typed tools; LLM optional for explanation/orchestration narrative
6. **Human-in-the-loop** — approval queue with execute/reject/re-plan
7. **Audit + explanation** — every node/tool/decision logged; human-readable rationale
8. **Frontend** — React + Vite Control Tower (dashboard, incidents, comparison, approvals, simulation, audit)
9. **Infra** — `.env.example`, Docker Compose, README start commands
10. **Tests** — unit, integration, and e2e covering the 10 edge cases and the demo flow

---

## 6. What needs to be modified

| File | Change |
| --- | --- |
| `README.md` | Expand with architecture summary, local run, demo script, env vars. Keep the existing product sentence. |

No other existing files exist to modify. Do not invent a migration of an unused framework.

---

## 7. Proposed architecture

See `ARCHITECTURE.md` for the full design. Summary:

```text
Control Tower UI (React + Vite)
        │
        ▼
FastAPI API  (/api/* + OpenAPI)
        │
        ▼
LangGraph Orchestrator  (LLM = reasoning only; engines = truth)
        │
        ├── Incident / Impact / Optimization nodes
        ▼
Typed Tool Layer  →  Deterministic Python engines
        │
        ▼
Approval Engine  →  Simulated Execution  →  Audit + Explanation
        │
        ▼
SQLAlchemy  →  SQLite (demo) or PostgreSQL
```

**Hard rules encoded in the plan:**

- LLM never computes money, SLA hours, capacity, or scores.
- Constraint engine cannot be bypassed by the agent.
- `additional_cost > 50000` **or** risk `HIGH`/`CRITICAL` requires human approval.
- Cost of exactly `$50,000` does **not** trigger cost-based approval.
- The pipeline remains usable if the LLM is down (deterministic fallback orchestrator).

**Chosen stack (greenfield, matches preference):**

| Concern | Choice | Why |
| --- | --- | --- |
| API | FastAPI + Pydantic v2 | Spec preference, OpenAPI for free |
| ORM | SQLAlchemy 2.x + Alembic-ready models | Portable SQLite/Postgres |
| Demo DB | SQLite file `data/reroute.db` | Zero-setup hackathon demo |
| Prod-shaped DB | PostgreSQL via `DATABASE_URL` | Preference, optional |
| Agent | LangGraph state machine | Spec preference |
| LLM | Provider via env (`openai` / `anthropic` / `none`) | Configurable, no hardcoded keys |
| Frontend | React 18 + Vite + TypeScript | Fastest production-quality Control Tower; no Next.js SSR needed for a dashboard SPA |
| Styling | CSS modules + a small design system (dark operations UI) | Professional Control Tower look without a heavy UI kit lock-in |
| Containers | `docker-compose.yml` (api + web + optional postgres) | Docker-compatible, local-first |

Auth is **out of scope for MVP**. The Control Tower is a single-operator demo with an `actor` string on audit/approval (`coordinator`).

---

## 8. Target repository layout

```text
Reroute.ai/
  README.md
  IMPLEMENTATION_PLAN.md
  ARCHITECTURE.md
  .env.example
  .gitignore
  docker-compose.yml
  backend/
    Dockerfile
    requirements.txt
    pytest.ini
    app/
      main.py                 # FastAPI entry
      config.py
      logging.py
      db.py
      seed.py
      models/
      schemas/
      api/                    # routers
      engines/                # deterministic logic
      agents/                 # LangGraph + fallback
      tools/                  # typed tool adapters
      services/               # incident processing facade
    tests/
  frontend/
    Dockerfile
    package.json
    src/
      pages/                  # dashboard, incident, approvals, simulation
      api/                    # typed client
      components/
```

**Entry points (to be created in later phases):**

| Process | Command |
| --- | --- |
| Backend | `uvicorn app.main:app --reload --app-dir backend` (or `cd backend && uvicorn app.main:app --reload`) |
| Frontend | `cd frontend && npm run dev` |
| Seed | `python -m app.seed` from `backend/` |
| Tests | `pytest` from `backend/` |
| Docker | `docker compose up --build` |

---

## 9. Implementation phases

Work one phase at a time. After each phase: implement, run relevant tests, fix, update docs, then continue.

### Phase 1 — Analysis + architecture — **DONE (this document)**

**Deliverables:** `IMPLEMENTATION_PLAN.md`, `ARCHITECTURE.md`  
**Code changes:** none beyond these docs.

### Phase 2 — Database, models, seed data — **DONE**

**Added:**

- SQLAlchemy models for all domain entities
- Pydantic schemas
- SQLite bootstrap + `DATABASE_URL`
- Seed script with the SEA→ME/EU beachhead (Singapore / Shanghai / Mumbai / Dubai / Colombo / Rotterdam / Frankfurt), hazmat SKUs, critical customers, and ~90 days of delivered history
- `.env.example`, `.gitignore`, `requirements.txt`

**Will change:** `README.md` (setup stub)

**Preserve:** product README sentence

**Test:** model round-trip, seed counts, referential integrity — covered in `backend/tests/` (9 passing)

### Phase 3 — Disruption ingestion + impact analysis — **DONE**

**Added:**

- Disruption / incident APIs
- Deterministic severity triage
- Impact engine (shipments, orders, customers, inventory, routes, warehouses, $ exposure, SLA risk)
- Idempotent event processing (duplicate event_id / fingerprint)

**Test:** Singapore closure affects sea shipments through Singapore; severity CRITICAL when critical customers + high $ exposure — covered in `backend/tests/test_impact.py`

### Phase 4 — Routing + inventory optimization — **DONE**

Four-mode candidate generation and warehouse reallocation (safety stock respected, partial fills allowed).

### Phase 5 — Constraint engine — **DONE**

Hard filters for closed node, hazmat, capacity, SLA (with all-fail escalation), and budget; rejection reasons on every row.

### Phase 6 — Agent orchestration + tool calling — **DONE**

Deterministic pipeline orchestrator plus typed tools; LangGraph used when installed, same engines otherwise.

### Phase 7 — Human approval — **DONE**

`additional_cost > 50000` or HIGH/CRITICAL risk blocks execution until approve/reject. Reject re-plans.

### Phase 8 — Audit trail + explanation — **DONE**

Node/tool audit events and factor-based explanations (no chain-of-thought).

### Phase 9 — Frontend Control Tower — **DONE**

React + Vite dashboard, incidents, route comparison, approvals, simulation.

### Phase 10 — Testing + demo hardening — **DONE**

Unit/integration/e2e coverage, Docker Compose, README demo script.

---

## 10. Demo-critical seed design (Phase 2 must enable this)

The Singapore Port Closure demo must be **seeded, not random**.

Required seed facts:

- At least one **CRITICAL** customer with sea shipments currently routed via **Singapore**
- Those shipments’ remaining SLA window is too short for sea/rail/road alternatives but long enough for air
- Combined additional air cost for the recommended package **> $50,000** so approval is required
- At least one **hazmat** product that forbids air on some other shipment (Edge Case 4)
- Multiple warehouses with split inventory for supplier-outage scenario
- Carriers covering Air / Sea / Rail / Road with uneven hazmat and capacity
- Predefined scenario payloads matching the UI simulation page

---

## 11. Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Empty repo / all work is new | Scope overrun | Strict phase order; demo path first (Singapore closure) |
| LLM latency / missing keys during judging | Agent looks broken | Deterministic fallback orchestrator; LLM only for narrative |
| LLM invents numbers | Scoring / judging failure | Engines own all numerics; tools return structured facts |
| Random seed data | Demo does not hit >$50k or CRITICAL | Hand-authored scenarios, not `random()` for critical paths |
| Constraint engine too strict | Zero feasible routes | Edge Case 1/2: escalate + least-risk option + approval |
| SQLite locking under UI polling | Flaky demo | WAL mode, short transactions, single API worker for demo |
| Frontend/backend CORS or port mismatch | Demo fails to load | Document ports (`5173` / `8000`); compose network |
| Overbuilding auth/cloud | Wasted time | No auth, no cloud APIs, simulated carriers |
| LangGraph complexity | Slow Phase 6 | Thin graph wrapping engines; same engines used by HTTP and agent |

---

## 12. Testing strategy

### 12.1 Unit tests (pure engines, no LLM)

| Area | Assertions |
| --- | --- |
| Severity | LOW/MEDIUM/HIGH/CRITICAL thresholds |
| SLA | remaining hours vs candidate duration |
| Scoring | weights applied only after hard filters |
| Budget | overhead vs configurable max; `50000` vs `50001` |
| Hazmat | air rejected when forbidden |
| Capacity | insufficient capacity infeasible |
| Inventory | never allocate above available; respect safety stock |
| Approval | cost `>` 50000 or HIGH/CRITICAL risk |

### 12.2 Integration tests

`incident → impact → routing → constraints → decision` against seeded SQLite.

### 12.3 End-to-end tests

`disruption → process → approval → execute → audit` using FastAPI `TestClient`.

### 12.4 Minimum 10 test cases (Phase 10, written as engines land)

1. Singapore port closure → CRITICAL, sea shipments impacted  
2. Impact totals match filtered shipments/orders/customers  
3. Four-mode alternatives generated  
4. SLA/budget/hazmat/capacity rejections have reasons  
5. Inventory split across warehouses  
6. Cost `== 50000` does not require cost-based approval  
7. Cost `== 50001` requires approval; no execute until approve  
8. Duplicate disruption is idempotent  
9. No feasible route → human escalation  
10. Tool/LLM failure → audited, escalated, pipeline continues deterministically  

### 12.5 How each phase is verified

Run `pytest` after Phases 2–8 and 10. Phase 9 verified by the documented demo script plus API tests.

---

## 13. Definition of Done

Copied from the product spec. Unchecked until the corresponding phase lands.

- [x] Disruptions can be ingested
- [x] Severity is calculated
- [x] Impacted shipments / orders / customers identified
- [x] Inventory impact is calculated
- [x] Alternative routes generated (Air / Sea / Rail / Road)
- [x] SLA, budget, hazmat, capacity validated
- [x] Routes ranked
- [x] Inventory can be reallocated
- [x] Agent orchestrates tools
- [x] High-cost and high-risk decisions require approval
- [x] Approved decisions execute; rejected decisions re-plan
- [x] Audit + human-readable explanations
- [x] Simulation scenarios work
- [x] Edge cases handled
- [x] Automated tests pass
- [x] UI: incidents, alternatives, approvals, audit
- [x] README + `.env.example` + local run commands

---

## 14. Next action

Run the local demo (API on 8000, UI on 5173) and walk the Singapore Port Closure script in the README.
