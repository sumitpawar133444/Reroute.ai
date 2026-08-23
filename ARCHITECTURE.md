# Architecture — Reroute.ai Supply Chain Control Tower

**Status:** Hackathon MVP complete (Phases 1–10). Deterministic engines own numbers; HITL gates high-cost/high-risk execution; Control Tower UI is the operator surface.  
**Companion:** `IMPLEMENTATION_PLAN.md`

This document is the implementation contract for Phases 2–10. Numerical truth lives in Python engines. The LLM, when present, only orchestrates and narrates.

---

## 1. Product shape

Reroute.ai is an **AI Supply Chain Control Tower**, not a chat UI.

An operator:

1. Sees the live network and KPIs
2. Injects or simulates a disruption
3. Watches deterministic impact + constrained re-routing
4. Approves high-cost or high-risk actions
5. Inspects audit and explanation

Autonomous execution is allowed only when cost and risk are below the HITL threshold.

---

## 2. System context

```text
┌─────────────────────────────────────────────────────────────────┐
│                     SUPPLY CHAIN CONTROL TOWER                   │
│                     React + Vite  (port 5173)                    │
└──────────────────────────────┬──────────────────────────────────┘
                               │ HTTP / JSON
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI  (port 8000)                     │
│  REST  │  OpenAPI  │  structured logs  │  /health                │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Agent Orchestrator                          │
│         LangGraph  +  deterministic fallback runner              │
│         LLM optional (openai | anthropic | none)                 │
└───────┬─────────────────┬─────────────────┬─────────────────────┘
        │                 │                 │
        ▼                 ▼                 ▼
 Incident Agent     Impact Agent     Optimization Agent
 (severity +        (deterministic   (candidates + score
  classification)    SQL + math)      + inventory)
        │                 │                 │
        └────────┬────────┴────────┬────────┘
                 ▼                 ▼
           Typed Tool Layer   Constraint Engine
                 │                 │
                 ▼                 ▼
        Decision + HITL      Simulated Execution
                 │                 │
                 ▼                 ▼
              Audit Log       Explanation Engine
                 │
                 ▼
              SQLAlchemy  →  SQLite (demo)  |  PostgreSQL
```

External carriers, ports, and WMS systems are **simulated** behind `app/integrations` ports (`CarrierExecutor`, `WarehouseExecutor`). The Control Tower is multi-role (admin / coordinator / analyst / viewer) with org-level HITL policy. Live Maersk / SAP / AIS clients replace the sandbox adapters without changing the optimizer.

---

## 3. Design rules (non-negotiable)

| # | Rule | Enforcement |
| --- | --- | --- |
| 1 | LLM is not the source of truth for numbers | Engines compute cost, hours, scores, exposure |
| 2 | LLM cannot bypass constraints | Scoring runs only on constraint-passed candidates |
| 3 | High-cost / high-risk never auto-executes | Approval engine gates `execute_reroute` |
| 4 | Every execution has an audit record | Execution tool writes audit in the same transaction |
| 5 | Every rejected route has a reason | `rejection_reasons[]` on candidates |
| 6 | Recommendations are explainable | Explanation built from stored factors, not CoT |
| 7 | Tools have strict schemas | Pydantic in / Pydantic out |
| 8 | LLM outage does not stop operations | Fallback orchestrator calls engines directly |
| 9 | External APIs are mocked | `tools/` talk to DB + simulators only |
| 10 | Modular adapters | Carrier/inventory tools are replaceable |

**HITL rule (exact):**

```text
IF additional_cost > 50000
OR risk_level == HIGH
OR risk_level == CRITICAL
THEN approval_required = true
AND execution is blocked until APPROVED
```

- `$50,000` → no **cost-based** approval (still check risk)
- `$50,001` → approval required

---

## 4. Technology stack

| Layer | Technology |
| --- | --- |
| API | Python 3.11+, FastAPI, Uvicorn |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| DB (demo) | SQLite `data/reroute.db` with WAL |
| DB (optional) | PostgreSQL via `DATABASE_URL` |
| Agent | LangGraph |
| LLM | OpenAI and/or Anthropic, selected by `LLM_PROVIDER` |
| Frontend | React 18, TypeScript, Vite |
| HTTP client | Fetch wrapper with typed DTOs |
| Tests | pytest, httpx `TestClient` |
| Containers | Docker + Compose |
| Config | `pydantic-settings` from environment |

No cloud-only services in the MVP.

---

## 5. Configuration

`.env.example` (to be added in Phase 2):

```text
APP_ENV=local
LOG_LEVEL=INFO
DATABASE_URL=sqlite:///./data/reroute.db
LLM_PROVIDER=none
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
OPENAI_MODEL=gpt-4o-mini
ANTHROPIC_MODEL=claude-sonnet-4-20250514
MAX_BUDGET_OVERHEAD=75000
APPROVAL_COST_THRESHOLD=50000
OPT_WEIGHT_SLA=0.40
OPT_WEIGHT_COST=0.25
OPT_WEIGHT_TRANSIT=0.15
OPT_WEIGHT_PRIORITY=0.10
OPT_WEIGHT_RISK=0.10
ALLOW_SAFETY_STOCK_BREACH=false
CORS_ORIGINS=http://localhost:5173
```

Secrets never live in source. `LLM_PROVIDER=none` is the default demo mode.

---

## 6. Domain model

All IDs are stable string codes (`CUS-001`, `SHP-001`) for demo readability.

### 6.1 Entities

**Customer** — `customer_id`, `name`, `priority` (`STANDARD` \| `HIGH` \| `CRITICAL`), `region`, `sla_tier`

**Product** — `product_id`, `name`, `category`, `unit_value`, `hazmat`, `hazmat_class`

**Warehouse** — `warehouse_id`, `name`, `location`, `country`, `capacity`

**Inventory** — `inventory_id`, `warehouse_id`, `product_id`, `available_quantity`, `reserved_quantity`, `safety_stock`

**Order** — `order_id`, `customer_id`, `product_id`, `quantity`, `order_value`, `priority`, `order_date`, `required_delivery_date`, `sla_hours`, `status`

**Shipment** — `shipment_id`, `order_id`, `origin`, `destination`, `current_node`, `transport_mode` (`AIR` \| `SEA` \| `RAIL` \| `ROAD`), `carrier_id`, `quantity`, `departure_time`, `expected_arrival_time`, `status`, `route_id`

**Carrier** — `carrier_id`, `name`, `supported_modes` (JSON list), `supported_regions` (JSON list), `hazmat_supported`, `hazmat_classes` (JSON list), `capacity`, `base_rate`, `status`

**Route** — `route_id`, `origin`, `destination`, `intermediate_nodes` (JSON list), `transport_mode`, `distance_km`, `duration_hours`, `base_cost`, `capacity`, `available_capacity`, `risk_score`, `hazmat_allowed`

**DisruptionEvent** — `event_id`, `event_type` (`PORT_CLOSURE` \| `WEATHER_ANOMALY` \| `CARRIER_DELAY` \| `SUPPLIER_OUTAGE`), `location`, `severity`, `description`, `start_time`, `expected_duration_hours`, `affected_modes` (JSON list), `source`, `status`, `fingerprint` (idempotency)

**Incident** — one processed disruption plus aggregated impact; links event → decisions

**Decision** — `decision_id`, `incident_id`, `shipment_id`, `recommended_action`, `selected_mode`, `selected_route`, `additional_cost`, `expected_delay_hours`, `sla_compliant`, `risk_score`, `approval_required`, `approval_status`, `execution_status`, `reason`, `created_at`

**Approval** — queue item wrapping one or more decisions for an incident (`PENDING` \| `APPROVED` \| `REJECTED`)

**InventoryTransfer** — recommended moves between warehouses

**AuditEvent** — `audit_id`, `incident_id`, `timestamp`, `actor`, `action`, `tool_name`, `input_summary`, `output_summary`, `decision`, `reason`, `status`, `trace_id`, `agent_node`, `execution_time_ms`, `error`

### 6.2 Key enumerations

```text
Severity:     LOW | MEDIUM | HIGH | CRITICAL
Priority:     STANDARD | HIGH | CRITICAL
Mode:         AIR | SEA | RAIL | ROAD
EventType:    PORT_CLOSURE | WEATHER_ANOMALY | CARRIER_DELAY | SUPPLIER_OUTAGE
Approval:     PENDING | APPROVED | REJECTED | NOT_REQUIRED
Execution:    PENDING | EXECUTED | FAILED | SKIPPED | BLOCKED
```

---

## 7. Seed network (meaningful, not random)

Minimum volumes: 10 customers, 20 products, 5 warehouses, 50 inventory rows, 100 orders, 50 shipments, 10 carriers, 50 routes.

### 7.1 Geography

Hubs: **Singapore, Shanghai, Mumbai, Dubai, Colombo, Rotterdam, Frankfurt**, plus last-mile nodes (Johor, Abu Dhabi). Beachhead corridor: Asia → Singapore → Middle East / Europe.

### 7.2 Demo-critical facts

**Scenario 1 — Singapore Port Closure (primary demo)**

- Several in-flight **SEA** shipments with `current_node` or route via Singapore
- Mix of CRITICAL and HIGH customers
- Remaining SLA window ≈ 30–40 hours
- Sea/rail/road alternatives ≥ 48 hours → SLA fail
- Air alternatives ≈ 18–24 hours → SLA pass
- Package additional cost **> $50,000**
- Severity lands **CRITICAL**

**Scenario 2 — Dubai weather** — AIR + ROAD into Dubai delayed; mixed SLA

**Scenario 3 — Supplier outage** — Warehouse / supplier node offline; inventory split B+C

**Scenario 4 — Carrier delay** — One carrier `status=DELAYED`; capacity shift

**Scenario 5 — High-cost critical shipment** — Single CRITICAL hazmat-capable air move, cost > $50k

### 7.3 Constraint fixtures

- Hazmat lithium / chemical SKUs: air forbidden on selected routes
- One carrier with no hazmat authority
- One route with `available_capacity` below a large shipment
- Safety stock on warehouse C so naive allocation would violate it

---

## 8. Engine architecture

All engines are pure-ish Python services. The agent tools are thin adapters.

### 8.1 Severity / incident triage (deterministic)

Inputs: event type, duration, affected modes, counts of impacted shipments/orders, customer priorities, revenue exposure.

```text
CRITICAL if any:
  - any CRITICAL customer impacted
  - revenue_exposure >= 100000
  - affected_shipments >= 15 AND SLA-at-risk >= 5
  - PORT_CLOSURE on a major hub (Singapore, Rotterdam, Shanghai, LA, Dubai)
    AND sea shipments impacted

HIGH if:
  - HIGH customers impacted OR revenue_exposure >= 50000
  - OR major SLA risk (sla_at_risk >= 5)

MEDIUM if:
  - moderate delay / potential SLA impact

LOW otherwise
    (minor delay, no SLA risk, low financial impact)
```

The LLM may *label* the narrative; it may not override this severity.

### 8.2 Impact analysis (deterministic)

Filter, do not prompt:

- Shipments whose origin, destination, `current_node`, or route `intermediate_nodes` match `location`
- Or `transport_mode` ∈ `affected_modes` for that location
- Or `carrier_id` matches a delayed carrier
- Or warehouse/supplier outage → inventory + open orders for that product/node

Output:

```json
{
  "affected_shipments": 18,
  "affected_orders": 12,
  "affected_customers": 7,
  "affected_inventory": 6,
  "affected_routes": 9,
  "affected_warehouses": 1,
  "revenue_exposure": 125000,
  "estimated_logistics_cost_impact": 63500,
  "sla_at_risk": 9
}
```

### 8.3 Route alternative engine

For each affected shipment, generate candidates across **AIR, SEA, RAIL, ROAD**:

- Match origin → destination (or nearest hub substitution when a node is closed)
- Attach a feasible carrier (mode + region + remaining capacity)
- Compute `cost`, `duration_hours`, `risk_score`
- Stamp `sla_compliant`, `hazmat_compliant`, `budget_compliant`, `capacity_available`, `feasible`

Closed nodes are not used as `intermediate_nodes`.

### 8.4 Constraint engine (hard filters first)

Order of application:

1. Capacity — reject if shipment quantity > remaining route/carrier capacity  
2. Hazmat — reject if product.hazmat and (carrier lacks support **or** mode/route forbids class)  
3. SLA — reject if `now + duration > required_delivery` **unless** no remaining feasible route (then flag `sla_breach` and keep least-risk for HITL)  
4. Budget — reject if extra cost > `MAX_BUDGET_OVERHEAD` **unless** operator approval is the only path (Edge Case 3 → do not auto-execute)  
5. Customer priority — **not a hard reject**; changes optimizer weights

Every reject stores `rejection_reasons: [{code, message}]`.

**Priority weight modifiers:**

| Priority | SLA weight bump | Cost weight bump |
| --- | --- | --- |
| CRITICAL | +0.15 on SLA (taken from cost) | lower cost weight |
| HIGH | balanced default | default |
| STANDARD | −0.10 on SLA, +0.10 on cost | prefer cheaper |

Weights are renormalized to 1.0. Base weights come from env.

### 8.5 Optimizer

```text
Generate candidates
    → hard constraints
    → drop infeasible (except SLA-all-fail / budget-all-fail edge cases)
    → score remainder
    → rank
    → select best
```

```text
overall = w_sla * sla_score
        + w_cost * cost_score
        + w_transit * transit_score
        + w_priority * priority_score
        + w_risk * risk_score
```

Default: `0.40 / 0.25 / 0.15 / 0.10 / 0.10`.

Scores are 0–1, higher better. `risk_score` in the formula is inverted risk (lower route risk → higher score).

### 8.6 Inventory reallocation

On supplier/warehouse disruption:

1. Demand = open order qty for affected products  
2. Other warehouses: `allocatable = available - safety_stock` (unless `ALLOW_SAFETY_STOCK_BREACH`)  
3. Greedy by (transfer duration, then cost), split across sites  
4. Never allocate more than available  
5. Partial allocation is valid (Edge Case 5)

### 8.7 Approval engine

Incident-level `additional_cost` = sum of selected decision extras.

`risk_level` = max(incident severity, max selected route risk bucket).

If approval required → persist `Approval(PENDING)`, set decisions `execution_status=BLOCKED`.

### 8.8 Execution engine (simulated)

On approve:

- Update shipment `transport_mode`, `carrier_id`, `route_id`, `expected_arrival_time`, `status`
- Decrement new route/carrier capacity; release old
- Apply inventory transfers
- Write audit `REROUTE_EXECUTED`
- Idempotent: already-executed decisions return `409` / domain error `ALREADY_EXECUTED`

On reject:

- Mark approval `REJECTED`
- Enter **re-plan** node with exclusion constraints (rejected recommendation cannot be immediately re-selected unless it is the only option, in which case escalate again)

### 8.9 Explanation engine

Template from stored facts only. Example structure:

```text
Recommended Action
Move shipment SHP-001 from Sea to Air.

Why?
1. <disruption fact>
2. <constraint rejects>
3. <selected feasibility>
4. <cost>
5. <approval rule if any>
```

No hidden chain-of-thought. If LLM is used, it only paraphrases the structured factor list.

---

## 9. Agent orchestration

### 9.1 State

```python
class SupplyChainState(TypedDict, total=False):
    trace_id: str
    incident: dict
    severity: str
    affected_shipments: list
    affected_orders: list
    affected_customers: list
    affected_inventory: list
    route_candidates: list
    feasible_routes: list
    recommendations: list
    selected_actions: list
    estimated_cost: float
    risk_level: str
    approval_required: bool
    approval_status: str
    execution_status: str
    audit_events: list
    errors: list
    explanation: str
```

### 9.2 Graph

Implemented as a LangGraph `StateGraph` in `app/agents/graph.py`, compiled once
per process and driven by `run_orchestrator`. `process_disruption` routes every
API and test path through it.

```text
START
  → ingest_event
       ├─ already_processed ──────────────────────────────► END   (idempotency guard)
       └─ continue
            → analyze_impact              (severity + blast radius)
            → generate_route_options      (Air / Sea / Rail / Road)
            → validate_constraints        (hazmat, closed node, capacity, SLA, budget)
            → optimize_decision           (weighted score, capacity reservation, persist plan)
            → check_approval_requirement  (HITL gate)
                 ├─ escalate → await_human_approval ──────► END
                 └─ execute  → execute_plan ──────────────► END
```

The two conditional edges are the product's real decision points: the
idempotency guard, and the HITL gate (`additional_cost > 50000` or risk
`HIGH`/`CRITICAL`).

**State** — `SupplyChainState` (`app/agents/state.py`) is a `TypedDict`; `visited`
and `errors` use `operator.add` reducers so each node appends to the run trace.
The SQLAlchemy session travels in `config["configurable"]["runtime"]`, never in
graph state, because state is data and the session is a request-scoped resource.

**No checkpointer is attached.** Approval arrives in a later HTTP request, and
the pending `Approval` row is already the durable source of truth — a graph
checkpoint would be a competing one. `await_human_approval` is therefore a
terminal node rather than a LangGraph `interrupt`. Rejection re-planning is
handled by `reject_incident`, which re-enters the same stage functions with
exclusion constraints.

If LangGraph is unavailable, `run_disruption_pipeline` (`app/pipeline.py`)
executes the identical stage functions in the same order. Both paths share one
implementation, and `test_agent_graph.py` asserts they produce the same
decision. That satisfies Rule 8.

### 9.3 Tool catalog

Each tool: description, Pydantic input, Pydantic output, try/except, audit log, no swallowed errors.

| Tool | Engine |
| --- | --- |
| `get_affected_shipments` | impact |
| `get_shipment_details` | db |
| `get_order_details` | db |
| `get_customer_priority` | db |
| `get_inventory` | db |
| `get_warehouse_inventory` | db |
| `get_route_options` | routing |
| `get_carrier_rates` | routing |
| `check_route_capacity` | constraints |
| `check_hazmat_compliance` | constraints |
| `check_sla` | constraints |
| `calculate_route_cost` | routing |
| `calculate_inventory_transfer` | inventory |
| `optimize_routes` | optimizer |
| `allocate_inventory` | inventory |
| `request_human_approval` | approval |
| `execute_reroute` | execution (blocked if pending approval) |
| `write_audit_log` | audit |

The LLM may choose tool order **inside** a node; it may not skip `validate_constraints` or call `execute_reroute` when `approval_required` and not approved. The execution tool re-checks the gate.

---

## 10. API surface

Prefix: `/api`. OpenAPI at `/docs`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness |
| GET | `/api/dashboard` | Control Tower KPIs |
| GET | `/api/incidents` | List |
| POST | `/api/incidents` | Create from disruption payload |
| GET | `/api/incidents/{id}` | Detail + impact + recommendations |
| POST | `/api/incidents/{id}/process` | Run agent pipeline |
| POST | `/api/disruptions` | Ingest event |
| GET | `/api/disruptions` | List |
| GET | `/api/disruptions/{id}` | Detail |
| POST | `/api/disruptions/{id}/process` | Process event → incident |
| GET | `/api/shipments` | List / filter |
| GET | `/api/shipments/{id}` | Detail |
| GET | `/api/orders` | List |
| GET | `/api/inventory` | List |
| GET | `/api/routes` | List |
| GET | `/api/decisions` | List |
| GET | `/api/decisions/{id}` | Detail |
| GET | `/api/approvals` | Queue |
| GET | `/api/approvals/{id}` | Detail |
| POST | `/api/approvals/{id}/approve` | Execute gated actions |
| POST | `/api/approvals/{id}/reject` | Re-plan |
| GET | `/api/audit/{incident_id}` | Timeline |
| POST | `/api/simulation/run` | Named or custom scenario |
| GET | `/api/simulation/scenarios` | Predefined scenarios 1–5 |

Error model:

```json
{
  "error": {
    "code": "ALREADY_EXECUTED",
    "message": "Decision DEC-001 already executed",
    "trace_id": "..."
  }
}
```

Domain codes include: `DUPLICATE_EVENT`, `NO_FEASIBLE_ROUTE`, `APPROVAL_REQUIRED`, `INVALID_APPROVAL`, `ALREADY_EXECUTED`, `TOOL_FAILURE`, `LLM_UNAVAILABLE`, `DATABASE_ERROR`.

---

## 11. Frontend information architecture

**Visual language:** dark operations console (control-tower), dense but readable, status color for severity.

### Pages

1. **Dashboard** — Active Incidents, Critical Incidents, Shipments at Risk, Orders at Risk, Revenue Exposure, Additional Logistics Cost, Pending Approvals. Optional simple network snapshot (nodes + in-flight counts).
2. **Incidents** — table: Incident, Type, Location, Severity, Affected Shipments, Financial Impact, Status.
3. **Incident detail** — summary, impact, affected shipments/orders/customers, route comparison table, constraint results, recommended action, cost, SLA, risk, approval, audit timeline, explanation.
4. **Approvals** — cards with Approve / Reject.
5. **Simulation** — scenario picker + parameters (location, duration, severity, affected mode) + Simulate.

### Route comparison (required)

| Mode | Cost | ETA | SLA | Risk | Status |
| --- | ---: | --: | --- | ---- | --- |
| Sea | $12K | 96h | FAIL | Low | Rejected — SLA |
| … | | | | | |
| Air | $42K | 24h | PASS | Low | Selected |

Rejected rows always show **why**.

Polling: 2s while `status=PROCESSING`, otherwise 10s or on action.

---

## 12. Observability

JSON logs on stdout:

```text
timestamp, level, trace_id, incident_id, agent_node, tool_name,
execution_time_ms, status, error
```

Every graph node and tool call emits one log + one audit row (audit may omit ultra-chatty internals). Failures are logged at ERROR and written as `status=FAILED` audit events, then escalated to HITL when the pipeline cannot complete safely.

---

## 13. Security

- No hardcoded API keys or DB passwords
- CORS limited to configured origins
- SQLite file not committed (`data/` gitignored)
- Approve/reject are unauthenticated in MVP (single-operator demo) but still audited with `actor`
- LLM payloads contain IDs and aggregates, not secrets

---

## 14. Error handling and edge cases

| Case | Behavior |
| --- | --- |
| No alternative route | Escalate; approval required; no auto execute |
| All options violate SLA | Flag `sla_breach`; recommend least-risk; approval required |
| All routes exceed budget | No auto execute; human approval |
| Hazmat cannot use Air | Air `hazmat_compliant=false`, rejected with reason |
| Warehouse short inventory | Partial allocation + next warehouse |
| Critical customer | SLA weight increased |
| Cost = 50000 | No cost-based HITL |
| Cost = 50001 | HITL required |
| Duplicate disruption | Same fingerprint → return existing incident, no second reroute |
| Tool / LLM failure | Catch, audit, continue via engines or escalate |
| Invalid approval | 409 with `INVALID_APPROVAL` |
| Already executed | 409 `ALREADY_EXECUTED` |
| DB failure | 503 `DATABASE_ERROR`, no partial execute |

---

## 15. Local run (target after Phase 9–10)

```text
# backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy ..\.env.example .env
python -m app.seed
uvicorn app.main:app --reload --port 8000

# frontend
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. API docs: `http://localhost:8000/docs`.

Docker: `docker compose up --build`.

---

## 16. Demo sequence (must work)

1. Operator opens dashboard and sees the seeded network KPIs  
2. Simulation → **Singapore Port Closure**  
3. Event ingested; agent processes  
4. Severity **CRITICAL**  
5. Affected shipments listed  
6. Financial + SLA impact shown  
7. Air / Sea / Rail / Road compared  
8. Constraints reject invalid modes with reasons  
9. Optimizer selects best feasible (Air for the demo shipments)  
10. Additional cost **> $50,000**  
11. Auto-execution blocked  
12. Approval card appears  
13. Operator **Approves**  
14. Simulated reroute updates shipment mode/carrier/route  
15. Dashboard KPIs refresh  
16. Audit timeline lists ingest → classify → impact → options → rejects → cost → HITL → execute  
17. Explanation lists the decision factors  

---

## 17. Module boundaries (Phase 2+)

```text
api/        HTTP only. No scoring math.
services/   IncidentProcessor facade used by API and tests.
agents/     Graph + LLM binding + fallback.
tools/      Schema + audit wrapper around engines.
engines/    All deterministic truth.
models/     SQLAlchemy.
schemas/    Pydantic API/tool DTOs.
seed.py     Idempotent demo world.
```

API and agents must both call `IncidentProcessor`, never duplicate pipelines.

---

## 18. What this phase does *not* include

- Application source code
- Framework migrations (none exist)
- Real carrier / GPS / weather APIs
- User authentication
- Multi-tenant SaaS

Phase 2 starts from this contract.
