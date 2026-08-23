# Reroute.ai — AI Supply Chain Disruption Control Agent

## 1. Team Details

- **Team name:** The Brew Crew
- **Project:** Reroute.ai — AI Supply Chain Control Tower
- **Problem statement selected:** Supply Chain Disruption Control Agent

## 2. Problem Statement in Short

Global supply chains break regularly — ports close, weather halts air and road movement, carriers fail, suppliers go dark. The moment one node fails, a planner must answer four questions fast: *which shipments are hit, what does it cost, what are the alternatives, and is the alternative actually allowed?*

Today those answers are assembled manually across ERP screens, carrier emails, and spreadsheets — taking hours or days while SLA penalties and revenue exposure accumulate silently.

The problem statement asks for an AI agent that detects a disruption, assesses its true impact, proposes a recovery plan, and acts on it — without handing irreversible, expensive decisions to a language model.

## 3. Understanding of the Problem Statement

Detection is not the hard part. Most enterprises already receive disruption signals. The hard part is producing a **decision an operations team will actually trust and execute.**

We focused on three specific failure modes named in the PS:

1. **Impact blindness.** A port closure is not the problem; the shipments, orders, customers, and revenue sitting behind it are. Impact must be computed from live records, not estimated.
2. **Infeasible recommendations.** A plan that puts hazmat cargo on air freight, routes through the closed node, or books capacity that does not exist is worse than no plan. Feasibility must be checked before ranking, not after.
3. **Unaccountable automation.** No enterprise will let an AI spend $200,000 on emergency freight unsupervised, and no auditor will accept "the model decided" as a reason.

This shaped one non-negotiable design decision: **the LLM never computes money, SLA, capacity, or risk.** Every financial and feasibility number comes from deterministic Python engines, so the same disruption always produces the same answer. The LLM is limited to orchestration and narration. We also treat *rejection reasons* as a first-class output — knowing **why** sea, rail, and road failed is what makes the recommendation credible.

**Scope we deliberately chose:** a decision layer for an enterprise shipper, sitting *above* WMS/TMS/ERP rather than replacing them, proven on one beachhead corridor — **Asia → Singapore → Middle East / Europe**.

## 4. Idea Summary

**Reroute.ai is an AI Supply Chain Control Tower** that closes the loop from disruption to executed recovery, with a human gate on high-stakes actions.

When a disruption occurs, the system scores its severity, computes exact operational and financial impact, generates alternatives across **air, sea, rail, and road**, eliminates infeasible options, ranks what survives, reallocates inventory when a node is down, and then either executes automatically or stops and asks a human.

What makes it practical and different:

- **Deterministic truth.** Engines own all numbers; results are reproducible and testable.
- **A hard human-in-the-loop rule.** Extra cost **greater than $50,000**, or risk **HIGH/CRITICAL**, blocks execution until a coordinator approves.
- **Explainable by construction.** Every rejected route carries a reason code (`CLOSED_NODE`, `HAZMAT_AIR_FORBIDDEN`, `SLA`, `CAPACITY`, `BUDGET`).
- **No single point of failure.** With no LLM configured, the deterministic path still runs end to end.

## 5. Proposed Solution

### System flow

```text
Disruption event  →  Severity engine  →  Impact engine (shipments, orders, revenue, SLA)
                                                  ↓
                              Route options across Air / Sea / Rail / Road
                                                  ↓
                     Constraint engine  →  hazmat, closed node, capacity, SLA, budget
                                                  ↓
                          Optimizer  →  weighted score (SLA, cost, transit, risk, priority)
                                                  ↓
                 HITL gate:  cost > $50,000  OR  risk HIGH/CRITICAL ?
                       ├── yes →  Coordinator approves / rejects
                       └── no  →  Auto-execute
                                                  ↓
                        Execution (transactional)  +  immutable audit trail
```

### Main features

- **Severity + impact engines** — classify CRITICAL/HIGH/MEDIUM/LOW from real record counts, revenue exposure, and customer priority.
- **Constraint + optimization engines** — reject infeasible options with reasons, then rank survivors on a weighted score tuned by customer priority.
- **Inventory reallocation** — cover demand from alternate warehouses when a supplier node fails.
- **Approval, execution, audit** — gate risky plans, execute transactionally, log every step.
- **Role-based control tower UI** — Admin, Coordinator, Analyst, and Viewer each see a desk matched to their permissions.

### User flow

A coordinator sees network health and exposure → a disruption arrives or is simulated → the incident workspace shows impact, the recommended plan, and *why* each route passed or failed → approve or reject → execution and audit update live.

### Technology and assumptions

FastAPI + Pydantic v2, SQLAlchemy 2.x with Alembic migrations, PostgreSQL (SQLite locally), optional LangGraph/LLM orchestration, React 18 + TypeScript + Vite, Docker, deployed on Vercel and Render.

Carrier, WMS, and AIS integrations are simulated behind replaceable adapter ports; corridor data is synthetic but realistic and deterministic; execution is simulated rather than a live carrier booking.

## 6. MVP Description

The MVP is **built and running**, covering the full disruption-to-audit loop.

**Included:** the deterministic engines; five disruption scenarios (Singapore port closure, Dubai weather, Shanghai supplier outage, carrier delay, high-cost critical); a seeded seven-node corridor with orders, shipments, inventory, and 90 days of delivered history; the HITL approval gate; simulated execution; full audit trail; and the role-based control tower UI.

**What users can do:** monitor network health, inject a disruption, inspect computed impact, compare all four modes with rejection reasons, approve or reject the AI plan, and trace every action in the audit log.

**Final demonstration (Singapore Port Closure):**

1. Run the scenario → severity returns **CRITICAL** with stated reasons.
2. Open the incident → sea/rail/road show *why* they fail; **air** is selected.
3. Extra cost exceeds **$50,000** → execution is blocked, approval required.
4. Coordinator approves → shipment `SHP-001` moves **Sea → Air**.
5. Dashboard, network map, and audit trail update. Re-running the scenario is idempotent.

**Not in the first version:** live carrier/ERP API bookings, ML-based disruption forecasting, multi-tenant billing, and mobile apps.

**Why this proves the solution:** it demonstrates the complete loop on real computed numbers, shows the safety gate actually blocking a costly action, and remains fully functional with the LLM disabled.

## 7. Impact and Feasibility

**Expected impact.** Disruption response collapses from hours of manual cross-checking into one reviewed screen. Recovery decisions become consistent, explainable, and auditable — while humans retain control of every expensive or high-risk action.

**Why it is practical.** It layers above existing WMS/TMS/ERP instead of replacing them, so adoption requires no system migration. It runs on a laptop or via Docker, uses no cloud-only services, and treats the LLM as optional.

**Feasibility.** The MVP is complete and deployed, backed by 40+ automated backend tests covering severity thresholds, the exact HITL boundary, routing constraints, and API contracts.

**Risks and mitigations.**

| Risk | Mitigation |
| --- | --- |
| Synthetic data questioned as unrealistic | Hand-authored corridor modelled on real trade lanes; deterministic and inspectable |
| LLM unavailable or unreliable | Deterministic fallback runs the entire workflow |
| Over-automation concerns | Hard HITL rule re-checked in the execution layer, not just the UI |
| Live integration effort | Carrier/WMS logic isolated behind adapter ports |
