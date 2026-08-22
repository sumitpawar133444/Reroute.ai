# UI transformation plan — ReRoute AI Control Tower

**Status:** Phase 1 complete (analysis only). No product UI rewrite in this document’s commit scope.  
**Rule:** Do not rebuild. Reuse working APIs, engines, and the Singapore demo loop. Do not invent business metrics in the UI.

---

## 1. Current architecture

| Layer | What exists |
| --- | --- |
| Frontend | Vite + React 18 + TypeScript. **No router.** Single `App.tsx` (~690 lines) with view state. |
| Styling | One `styles.css` file, CSS variables, dark ops theme. No component library. |
| State | Local `useState` / `useEffect`. Token in `localStorage`. No Redux/Query. |
| Auth | JWT + roles (`ADMIN` / `COORDINATOR` / `ANALYST` / `VIEWER`). `AUTH_REQUIRED=false` for judging; `/api/auth/me` works without a token. |
| Backend | FastAPI + SQLAlchemy. Postgres in demo `.env`; SQLite for pytest. |
| Truth | Deterministic Python engines own cost, SLA, capacity, scores. LLM is optional narration, **not** numeric source of truth. |
| Demo loop | Simulate Singapore port closure → CRITICAL → extra cost > $50k → HITL → approve → simulated Sea→Air on `SHP-001`. |

The frontend is a **single-file operations prototype**. The backend is already a decision pipeline (detect → impact → routes → constraints → score → HITL → execute → audit). The gap is presentation, not the agent.

---

## 2. Current UI (what judges see today)

Nav (sidebar): Dashboard, Incidents, Approvals, Simulation, Network, Connectors, Settings.

| Screen | What it does | Gap vs control-tower brief |
| --- | --- | --- |
| Dashboard | KPI row + incident table | KPIs only; no AI priority card, network health, live stream, ROI, attention queue |
| Incidents | Unfiltered table | No search/filters; no AI status column |
| Incident detail | Severity KPIs, reasons, explanation blob, 4-mode table for **first shipment only**, audit list | Not a workspace; no lifecycle, no full comparison, no confidence, no approve CTA |
| Approvals | Approve / Reject / Details | No alternative comparison (AI vs rail vs do-nothing) |
| Simulation | Scenario buttons + custom form | No before/after, no do-nothing vs AI plan |
| Network | Warehouse table | No graph, no node drawer, no risk |
| Connectors | Sandbox adapter cards | No ERP grouping, latency, data health |
| Settings | Org HITL threshold (admin) | Not a policy engine UI |

Unused by UI but **already on the API:** `/api/shipments`, `/api/orders`, `/api/inventory`, `/api/routes`, `/api/decisions`, `/api/notifications`, `/api/audit/{id}`, `/health`, `/api/llm/status`.

---

## 3. Existing reusable pieces

**Keep as-is (logic):**

- `GET /api/dashboard` — revenue, SLA penalty, extra logistics, pending approvals, corridor, in-transit, delivered 90d
- `GET /api/incidents`, `GET /api/incidents/{id}` — full impact snapshot, route_options with rejection_reasons, selected_actions, inventory_plan, approval, explanation, audit
- `POST /api/simulation/run` — Singapore + other scenarios
- `POST /api/approvals/{id}/approve|reject`
- `GET /api/network`, `/api/connectors`, `/api/org/policy`
- Role helpers: `canOperate` / `canApprove` / `canAdmin`
- Engines: severity, impact, routing, constraints, optimizer, approval (`> 50000` or HIGH/CRITICAL), execution, explanation, audit

**Keep, restyle:**

- Badge colors for CRITICAL / HIGH / MEDIUM / LOW / AWAITING_APPROVAL
- Route comparison table (must expand beyond first shipment)
- Audit timeline list (promote to visual decision timeline)
- Login / judging-mode `getMe()` path (`AUTH_REQUIRED=false`)

**Do not add:** react-router, map SDKs, chart libraries, or a generic chatbot unless a thin SVG/CSS graph or Cmd+K overlay needs no new dependency.

---

## 4. Missing functionality (product, not engines)

| Need | Backend today | Plan |
| --- | --- | --- |
| Network health % + per-node status | Node shipment/delayed counts | **Compose** from `/api/network` + open incidents (deterministic formula, labeled if simulated) |
| AI recommendation card on overview | Latest incident detail | **Compose** from incidents list + first pending approval / latest CRITICAL detail |
| Live event stream | Notifications + audit | **Compose** from `/api/notifications` + recent audit of open incidents |
| AI Command Center | `POST /api/llm/ping` only; engines not NL | New **structured** query endpoint that maps intents → existing engines/APIs. No free-form CoT. |
| Shipments / Inventory pages | Catalog APIs unused | New views on existing `/api/shipments`, `/api/inventory` |
| Execution page | Incident status EXECUTED + audit | New view over incidents + decisions |
| Audit page (global) | Per-incident audit only | New `GET /api/audit` list **or** client-side merge of incident audits (prefer one list endpoint) |
| What-if before/after | Simulation returns after-state only | Snapshot dashboard KPIs **before** `run`, then compare (no fake numbers) |
| Do-nothing vs AI vs planner | Not stored | **Compose** from impact (do-nothing) vs selected plan; planner alternative = reject/replan already exists |
| Confidence | Not a field | Deterministic score from constraint/tool completeness flags already on route_options |
| Predictive 24h risk | Not modeled | Optional **simulation-labeled** score from node delayed% + open incidents. Never call it live prediction. |
| Executive toggle | Same dashboard | View filter over the same metrics; omit trends if no history series |
| Trends vs yesterday | No time series | **Omit** until a real series exists |
| Connector latency / error rate | last_heartbeat, status only | Show what exists; mark latency/error as unavailable — do not invent 124ms / 0.02% |

---

## 5. API mapping (UI → endpoint → model → calculation)

| UI component | Endpoint | Data | Source of truth |
| --- | --- | --- | --- |
| Revenue at risk | `GET /api/dashboard` | `revenue_exposure` | Impact engine (active incidents) |
| SLA exposure | `GET /api/dashboard` | `sla_penalty_exposure` | At-risk orders × SLA-tier rate |
| Emergency logistics | `GET /api/dashboard` | `additional_logistics_cost` | Optimizer additional cost on active incidents |
| Pending approvals | `GET /api/dashboard` | `pending_approvals` | Approvals PENDING |
| Corridor | `GET /api/dashboard` | `corridor` | Config/constant |
| Incident list | `GET /api/incidents` | counts, severity, status, revenue | Incident rows |
| Incident workspace | `GET /api/incidents/{id}` | impact, shipments, routes, explanation, audit | Snapshot + engines |
| Route comparison | same | `route_options[]` | Routing + constraints |
| Why this decision | same | `explanation`, `severity_reasons`, `rejection_reasons` | Explanation engine |
| Approve / reject | `POST /api/approvals/{id}/…` | incident detail after | Approval + execution engines |
| Simulate | `POST /api/simulation/run` | incident detail | Scenarios + pipeline |
| Network nodes | `GET /api/network` | nodes, delayed, in_transit | Warehouse + shipment counts |
| Connectors | `GET /api/connectors` | status, heartbeat | Sandbox adapters |
| Policy | `GET/PATCH /api/org/policy` | threshold, budget, safety stock | Org row |
| Notifications | `GET /api/notifications` | HITL alerts | persist_approval |
| Shipments / inventory | `GET /api/shipments`, `/inventory` | catalog | Seed + execution |
| Health / LLM | `GET /health`, `/api/llm/status` | llm_configured, seeded | Config |
| Command Center | **new** `POST /api/command/ask` | structured cards | Intent router over existing reads; LLM optional for phrasing only |

---

## 6. Files to modify

**Frontend (split `App.tsx`; keep `api.ts`):**

- `frontend/src/styles.css` — design tokens, shell, badges, drawers
- `frontend/src/App.tsx` — shell + view switch only
- New: `shell/TopBar.tsx`, `shell/Sidebar.tsx`, `shell/StatusBar.tsx`
- New pages: Overview, Incidents, IncidentWorkspace, Shipments, Network, Inventory, Command, Simulation, Approvals, Execution, Audit, Integrations, Policies
- New UI primitives: `Kpi`, `Badge`, `Card`, `EmptyState`, `Skeleton`, `Drawer`, `CommandPalette`

**Backend (additive, no breaking changes):**

- Extend `DashboardResponse` only with fields that can be computed honestly (e.g. `network_health_pct`, `priority_incident_id`) — or compute health on the client from network + incidents
- `GET /api/audit` optional list (query params: incident, actor)
- `POST /api/command/ask` — allowlisted intents, returns cards, never invented costs
- Optional: `confidence` object on incident detail from existing flags (feasible routes, capacity, hazmat, SLA)

**Do not change:** approval threshold semantics (`additional_cost > 50000`), Singapore scenario IDs, HITL gate, seed demo shipments `SHP-001`… 

---

## 7. New components (minimum set)

1. Application shell (grouped nav + top bar + DEMO/SIMULATION chip)
2. Overview: KPI row, AI priority card, node health list, attention list, event stream, simulation-labeled impact
3. Incident workspace: lifecycle stepper, impact, recommendation, why, full route table, timeline, approve CTA
4. SVG/CSS corridor graph + node drawer (no map SDK)
5. Shipments + inventory tables using catalog APIs
6. Cmd+K command overlay (structured, not chat log)
7. Simulation before/after using a captured dashboard snapshot
8. Approvals with alternatives composed from route_options
9. Execution + audit pages
10. Integrations + policies restyle
11. Executive density toggle (same data)

---

## 8. API changes required

**Required for the wow flow without lying:**

1. Client-side (preferred) or dashboard: `network_health_pct` = f(delayed, blocked, critical incidents). Document the formula. Label **Simulation / demo environment**.
2. Incident detail: map `incident.status` → AI status (`Recommendation Ready`, `Approval Required`, `Executing`, …) in the UI; no schema change required.
3. Command Center: one intent endpoint **or** client-only routing of canned queries to existing GETs (faster, zero LLM dependency). Prefer client-first; add backend if judges need a documented `/api/command/ask`.

**Not required:** time-series trends, connector latency, fabricated ROI. If impact after execution is needed, re-fetch dashboard + incident (real post-approve numbers).

**Forbidden in UI:** hardcoded `$1.46M`, `94%`, `124ms`, `0.02%` unless the live API returns them.

---

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| Scope explosion | Ship shell + overview + incident workspace + simulation + approvals first; graph/command/executive next |
| Fake-metric pressure | Compose or omit; mark simulation |
| `App.tsx` size | Split files; keep view-state, not a new router |
| Polling every 3–4s | Poll only incident detail while open; overview on focus + after simulate/approve |
| Postgres VARCHAR / HITL | Already fixed (`AWAITING_APPROVAL` needs VARCHAR(32)); do not regress |
| LLM unused in path | Keep engines as source of truth; Command Center uses facts from APIs |
| Auth friction | Keep `AUTH_REQUIRED=false` and judging `getMe()` |

---

## 10. Recommended sequence (after this plan)

Aligned with the prompt phases, compressed for the hackathon:

| Phase | Outcome | Depends on |
| --- | --- | --- |
| 1 | This document | — |
| 2 | Shell, tokens, DEMO chip, Cmd+K stub | No API change |
| 3 | Overview on real dashboard + incidents + network + notifications | Compose only |
| 4 | Incident workspace (lifecycle, why, all shipments’ modes, timeline, approve) | Existing incident detail |
| 5 | Network SVG + inventory page | `/api/network`, `/api/inventory` |
| 6 | Command Center: canned queries → structured cards | Existing GETs |
| 7 | Simulation before/after snapshot | Existing `run` |
| 8 | Approvals alternatives + execution page | Approvals + decisions |
| 9 | Audit list, integrations restyle, policies | Optional `GET /api/audit` |
| 10 | Executive toggle | Same metrics |
| 11 | Empty/loading/error, a11y, 1440px | — |

**Hackathon wow path (must not regress):** Overview health → Simulation Singapore 48h → incident workspace recommendation → Approvals → Execute → overview numbers update from API.

---

## 11. Definition of done (honest)

Done when the UI makes **detect → impact → alternatives → constraints → recommend → explain → approve → execute → audit** obvious, using **only** engine/API numbers, with **SIMULATION / DEMO** visible, existing tests still passing, and Singapore Sea→Air still working.
