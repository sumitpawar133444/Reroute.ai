import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  approve,
  canAdmin,
  canApprove,
  canOperate,
  getApprovals,
  getConnectors,
  getDashboard,
  getIncident,
  getIncidents,
  getMe,
  getNetwork,
  getOrgPolicy,
  getScenarios,
  login,
  patchOrgPolicy,
  reject,
  runSimulation,
  setToken,
  type Approval,
  type AuthUser,
  type Connector,
  type Dashboard,
  type Incident,
  type IncidentDetail,
  type NetworkSnapshot,
  type OrgPolicy,
  type Scenario,
} from "./api";
import { LandingPage } from "./LandingPage";
import { ChatAssistant } from "./ChatAssistant";
import "./landing.css";
import "./styles.css";

type View = "dashboard" | "incidents" | "approvals" | "simulate" | "network" | "connectors" | "settings";

export function App() {
  const [path, setPath] = useState(() => window.location.pathname);

  useEffect(() => {
    const handlePopState = () => setPath(window.location.pathname);
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  const navigate = (nextPath: string) => {
    window.history.pushState({}, "", nextPath);
    setPath(window.location.pathname);
  };

  if (path === "/" || path === "") {
    return (
      <LandingPage
        onOpenApp={() => navigate("/app")}
        onOpenSimulation={() => navigate("/app?view=simulate")}
      />
    );
  }

  return <ControlTowerApp />;
}

function money(value: number) {
  return `$${Math.round(value).toLocaleString()}`;
}

function ControlTowerApp() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const [bootError, setBootError] = useState("");
  const initialView = new URLSearchParams(window.location.search).get("view");
  const [view, setView] = useState<View>(initialView === "simulate" ? "simulate" : "dashboard");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [toast, setToast] = useState("");

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => {
        setToken(null);
        setBootError("");
      })
      .finally(() => setReady(true));
  }, []);

  const showToast = (message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(""), 4000);
  };

  if (!ready) return <p className="login-shell">Loading control tower…</p>;

  if (!user) {
    return (
      <LoginPage
        hint={bootError}
        onAuthed={(next) => {
          setUser(next);
          setBootError("");
        }}
      />
    );
  }

  const openIncident = (id: string) => {
    setView("incidents");
    setSelectedId(id);
  };

  return (
    <div className="app">
      <nav className="nav">
        <div className="brand">REROUTE.<span>AI</span></div>
        <p className="sub" style={{ fontSize: 12, marginTop: 8 }}>
          {user.org_name}
          <br />
          Control Tower Lead
        </p>
        {(["dashboard", "incidents", "approvals", "simulate", "network", "connectors", "settings"] as View[]).map((item) => (
          <button
            key={item}
            className={view === item && !selectedId ? "active" : ""}
            onClick={() => {
              setSelectedId(null);
              setView(item);
            }}
          >
            {item === "simulate" ? "Simulation" : item[0].toUpperCase() + item.slice(1)}
          </button>
        ))}
        <div className="user-chip">
          <strong>{user.name}</strong>
          <span>{user.role} · planner</span>
          <button
            className="btn ghost"
            onClick={() => {
              setToken(null);
              setUser(null);
              setSelectedId(null);
            }}
          >
            Switch user
          </button>
        </div>
      </nav>
      <main className="main">
        {toast && <div className="toast">{toast}</div>}
        <ChatAssistant />
        {selectedId ? (
          <IncidentDetailPage id={selectedId} onBack={() => setSelectedId(null)} />
        ) : view === "dashboard" ? (
          <DashboardPage onOpen={openIncident} />
        ) : view === "incidents" ? (
          <IncidentsPage onOpen={setSelectedId} />
        ) : view === "approvals" ? (
          <ApprovalsPage role={user.role} onOpen={setSelectedId} onError={showToast} />
        ) : view === "simulate" ? (
          <SimulationPage role={user.role} onOpen={setSelectedId} onError={showToast} />
        ) : view === "network" ? (
          <NetworkPage />
        ) : view === "connectors" ? (
          <ConnectorsPage />
        ) : (
          <SettingsPage role={user.role} onError={showToast} />
        )}
      </main>
    </div>
  );
}

function LoginPage({ hint, onAuthed }: { hint: string; onAuthed: (user: AuthUser) => void }) {
  const [email, setEmail] = useState("coordinator@reroute.ai");
  const [password, setPassword] = useState("RerouteDemo!2026");
  const [error, setError] = useState(hint);
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await login(email, password);
      setToken(result.access_token);
      onAuthed(result.user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="login-shell">
      <form className="card login-card" onSubmit={submit}>
        <div className="brand">REROUTE.<span>AI</span></div>
        <h1>Control Tower</h1>
        <p className="sub">Helios Brands disruption desk. Judges can continue as the control-tower lead without a password.</p>
        {error && <p className="error">{error}</p>}
        <label>Email</label>
        <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
        <label>Password</label>
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
        <button className="btn primary" disabled={busy} type="submit">
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <button
          className="btn ghost"
          type="button"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setError("");
            try {
              setToken(null);
              onAuthed(await getMe());
            } catch (err) {
              setError((err as Error).message || "Sign-in required in this environment.");
            } finally {
              setBusy(false);
            }
          }}
        >
          Continue as control-tower lead
        </button>
        <p className="sub" style={{ marginTop: 16, marginBottom: 0 }}>
          Demo roles: <code>admin@</code>, <code>coordinator@</code>, <code>analyst@</code>, <code>viewer@reroute.ai</code>
          <br />
          Password: <code>RerouteDemo!2026</code>
        </p>
      </form>
    </div>
  );
}

function DashboardPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [data, setData] = useState<Dashboard | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    const load = () => {
      getDashboard().then(setData).catch((err: Error) => setError(err.message));
      getIncidents().then(setIncidents).catch(() => undefined);
    };
    load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, []);
  if (!data) return <p>{error || "Loading network…"}</p>;
  return (
    <>
      <h1>Control Tower</h1>
      <p className="sub">{data.corridor}. Planner desk for Helios Brands — sits above WMS/TMS, does not replace them.</p>
      <div className="kpis">
        <div className="kpi"><div className="label">Active incidents</div><div className="value">{data.active_incidents}</div></div>
        <div className="kpi danger"><div className="label">Critical</div><div className="value">{data.critical_incidents}</div></div>
        <div className="kpi warn"><div className="label">Shipments at risk</div><div className="value">{data.shipments_at_risk}</div></div>
        <div className="kpi warn"><div className="label">Orders at risk</div><div className="value">{data.orders_at_risk}</div></div>
        <div className="kpi"><div className="label">Revenue at risk</div><div className="value">{money(data.revenue_exposure)}</div></div>
        <div className="kpi"><div className="label">SLA penalty exposure</div><div className="value">{money(data.sla_penalty_exposure)}</div></div>
        <div className="kpi"><div className="label">Emergency logistics</div><div className="value">{money(data.additional_logistics_cost)}</div></div>
        <div className="kpi danger"><div className="label">Pending approvals</div><div className="value">{data.pending_approvals}</div></div>
        <div className="kpi"><div className="label">In transit</div><div className="value">{data.in_transit}</div></div>
        <div className="kpi"><div className="label">Delivered (90d)</div><div className="value">{data.delivered_last_90d}</div></div>
      </div>
      <div className="card">
        <h3>Incidents</h3>
        <IncidentTable rows={incidents} onOpen={onOpen} />
      </div>
    </>
  );
}

function IncidentsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    getIncidents().then(setRows).catch((err: Error) => setError(err.message));
  }, []);
  return (
    <>
      <h1>Incidents</h1>
      <p className="sub">Every processed disruption with financial and SLA impact.</p>
      {error && <p className="error">{error}</p>}
      <div className="card">
        <IncidentTable rows={rows} onOpen={onOpen} />
      </div>
    </>
  );
}

function IncidentTable({ rows, onOpen }: { rows: Incident[]; onOpen: (id: string) => void }) {
  return (
    <table>
      <thead>
        <tr>
          <th>Incident</th>
          <th>Severity</th>
          <th>Shipments</th>
          <th>Financial impact</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.incident_id} className="clickable" onClick={() => onOpen(row.incident_id)}>
            <td>{row.incident_id}</td>
            <td><span className={`badge ${row.severity}`}>{row.severity}</span></td>
            <td>{row.affected_shipment_count}</td>
            <td>{money(row.revenue_exposure)}</td>
            <td><span className={`badge ${row.status}`}>{row.status}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function IncidentDetailPage({
  id,
  onBack,
}: {
  id: string;
  onBack: () => void;
}) {
  const [detail, setDetail] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState("");
  const load = () => getIncident(id).then(setDetail).catch((err: Error) => setError(err.message));
  useEffect(() => {
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [id]);

  const grouped = useMemo(() => {
    const map = new Map<string, IncidentDetail["route_options"]>();
    for (const option of detail?.route_options || []) {
      const list = map.get(option.shipment_id) || [];
      list.push(option);
      map.set(option.shipment_id, list);
    }
    return map;
  }, [detail]);

  if (!detail) return <p>{error || "Loading incident…"}</p>;
  const firstShipment = [...grouped.keys()][0];
  const comparison = firstShipment ? grouped.get(firstShipment) || [] : [];

  return (
    <>
      <button className="btn ghost" onClick={onBack}>Back</button>
      <h1>{detail.incident.incident_id}</h1>
      <p className="sub">
        {detail.event.event_type.replaceAll("_", " ")} · {detail.event.location} · {detail.event.expected_duration_hours}h
      </p>
      <div className="kpis">
        <div className="kpi danger"><div className="label">Severity</div><div className="value">{detail.incident.severity}</div></div>
        <div className="kpi"><div className="label">Shipments</div><div className="value">{detail.impact.affected_shipments}</div></div>
        <div className="kpi"><div className="label">Revenue</div><div className="value">{money(detail.impact.revenue_exposure)}</div></div>
        <div className="kpi warn"><div className="label">Extra cost</div><div className="value">{money(detail.additional_cost)}</div></div>
        <div className="kpi"><div className="label">SLA at risk</div><div className="value">{detail.impact.sla_at_risk}</div></div>
        <div className="kpi"><div className="label">Risk</div><div className="value">{detail.risk_level || "—"}</div></div>
      </div>
      <div className="grid-2">
        <div className="card">
          <h3>Why this is {detail.incident.severity}</h3>
          <ul>{detail.impact.severity_reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
        </div>
        <div className="card">
          <h3>Recommended action</h3>
          <pre className="explain">{detail.explanation}</pre>
        </div>
      </div>
      <div className="card">
        <h3>Route alternatives {firstShipment ? `for ${firstShipment}` : ""}</h3>
        <table>
          <thead>
            <tr>
              <th>Mode</th>
              <th>Cost</th>
              <th>ETA</th>
              <th>SLA</th>
              <th>Risk</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {comparison.map((row) => (
              <tr key={row.mode} className={row.selected ? "selected-row" : ""}>
                <td>{row.mode}</td>
                <td>{money(row.cost)}</td>
                <td>{row.duration_hours}h</td>
                <td className={row.sla_compliant ? "pass" : "fail"}>{row.sla_compliant ? "PASS" : "FAIL"}</td>
                <td>{row.risk_score.toFixed(2)}</td>
                <td>
                  {row.status}
                  {row.rejection_reasons?.[0] ? ` — ${row.rejection_reasons[0].message}` : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card">
        <h3>Audit timeline</h3>
        <ul className="timeline">
          {detail.audit.map((event) => (
            <li key={event.timestamp + event.action}>
              <strong>{new Date(event.timestamp).toLocaleTimeString()}</strong> {event.action}
              {event.actor ? ` · ${event.actor}` : ""}
              {event.output_summary ? ` — ${event.output_summary}` : ""}
              {event.reason ? ` (${event.reason})` : ""}
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}

function ApprovalsPage({
  role,
  onOpen,
  onError,
}: {
  role: string;
  onOpen: (id: string) => void;
  onError: (message: string) => void;
}) {
  const [rows, setRows] = useState<Approval[]>([]);
  const [error, setError] = useState("");
  const allowed = canApprove(role);
  const load = () => getApprovals().then(setRows).catch((err: Error) => setError(err.message));
  useEffect(() => {
    load();
  }, []);
  return (
    <>
      <h1>Pending approvals</h1>
      <p className="sub">High-cost or high-risk actions wait here. Nothing executes until a coordinator decides.</p>
      {error && <p className="error">{error}</p>}
      {!allowed && <p className="sub">Your role can view the queue but cannot approve or reject.</p>}
      {rows.filter((row) => row.status === "PENDING").map((row) => (
        <div className="card" key={row.approval_id}>
          <div className="scenario">
            <div>
              <strong>{row.approval_id}</strong> · Incident {row.incident_id}
              <div className="sub">{row.recommended_action}</div>
              <div>Impact {money(row.additional_cost)} · SLA recovery {row.sla_recovery_pct}% · Risk {row.risk_level}</div>
              <div className="sub">{row.reason}</div>
            </div>
            <div className="actions">
              <button className="btn ghost" onClick={() => onOpen(row.incident_id)}>Details</button>
              <button
                className="btn primary"
                disabled={!allowed}
                onClick={() => approve(row.approval_id).then(load).catch((err: Error) => onError(err.message))}
              >
                Approve
              </button>
              <button
                className="btn danger"
                disabled={!allowed}
                onClick={() => reject(row.approval_id).then(load).catch((err: Error) => onError(err.message))}
              >
                Reject
              </button>
            </div>
          </div>
        </div>
      ))}
    </>
  );
}

function SimulationPage({
  role,
  onOpen,
  onError,
}: {
  role: string;
  onOpen: (id: string) => void;
  onError: (message: string) => void;
}) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [location, setLocation] = useState("Singapore");
  const [duration, setDuration] = useState(48);
  const [type, setType] = useState("PORT_CLOSURE");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const allowed = canOperate(role);
  useEffect(() => {
    getScenarios().then(setScenarios).catch((err: Error) => setError(err.message));
  }, []);
  const run = async (payload: Record<string, unknown>) => {
    if (!allowed) {
      onError("Viewers cannot inject disruptions.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const detail = await runSimulation(payload);
      onOpen(detail.incident.incident_id);
    } catch (err) {
      setError((err as Error).message);
      onError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <h1>Disruption simulator</h1>
      <p className="sub">Inject a scenario. The agent triages, scores constrained reroutes, and stops for approval when required.</p>
      {error && <p className="error">{error}</p>}
      <div className="card">
        {scenarios.map((scenario) => (
          <div className="scenario" key={scenario.scenario_id}>
            <div>
              <strong>{scenario.name}</strong>
              <div className="sub">{scenario.description}</div>
            </div>
            <button className="btn primary" disabled={busy || !allowed} onClick={() => run({ scenario: scenario.scenario_id })}>
              Simulate
            </button>
          </div>
        ))}
      </div>
      <div className="card">
        <h3>Custom disruption</h3>
        <div className="form-row">
          <div>
            <label>Type</label>
            <select value={type} onChange={(event) => setType(event.target.value)}>
              <option>PORT_CLOSURE</option>
              <option>WEATHER_ANOMALY</option>
              <option>CARRIER_DELAY</option>
              <option>SUPPLIER_OUTAGE</option>
            </select>
          </div>
          <div>
            <label>Location</label>
            <input value={location} onChange={(event) => setLocation(event.target.value)} />
          </div>
          <div>
            <label>Duration (hours)</label>
            <input type="number" value={duration} onChange={(event) => setDuration(Number(event.target.value))} />
          </div>
        </div>
        <div className="actions">
          <button
            className="btn primary"
            disabled={busy || !allowed}
            onClick={() =>
              run({
                event_type: type,
                location,
                expected_duration_hours: duration,
                description: `Simulated ${type} at ${location}`,
              })
            }
          >
            Simulate disruption
          </button>
        </div>
      </div>
    </>
  );
}

function NetworkPage() {
  const [data, setData] = useState<NetworkSnapshot | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getNetwork().then(setData).catch((err: Error) => setError(err.message));
  }, []);
  if (!data) return <p>{error || "Loading network…"}</p>;
  return (
    <>
      <h1>Network</h1>
      <p className="sub">Beachhead nodes on the Asia → Singapore → Middle East / Europe corridor.</p>
      <div className="kpis">
        <div className="kpi"><div className="label">Nodes</div><div className="value">{data.nodes.length}</div></div>
        <div className="kpi"><div className="label">Routes</div><div className="value">{data.routes}</div></div>
        <div className="kpi"><div className="label">In transit</div><div className="value">{data.in_transit}</div></div>
        <div className="kpi warn"><div className="label">Delayed / blocked</div><div className="value">{data.delayed}</div></div>
        <div className="kpi"><div className="label">Live connectors</div><div className="value">{data.connectors_sandbox}</div></div>
      </div>
      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Node</th>
              <th>Location</th>
              <th>Shipments</th>
              <th>Delayed</th>
              <th>SKU rows</th>
            </tr>
          </thead>
          <tbody>
            {data.nodes.map((node) => (
              <tr key={node.node_id}>
                <td>{node.name}</td>
                <td>{node.location}, {node.country}</td>
                <td>{node.shipments}</td>
                <td>{node.delayed}</td>
                <td>{node.inventory_skus}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function ConnectorsPage() {
  const [rows, setRows] = useState<Connector[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    getConnectors().then(setRows).catch((err: Error) => setError(err.message));
  }, []);
  return (
    <>
      <h1>Connectors</h1>
      <p className="sub">
        Execution is simulated through carrier and WMS adapters. This control tower orchestrates decisions; it does not replace those systems.
      </p>
      {error && <p className="error">{error}</p>}
      {rows.map((row) => (
        <div className="card" key={row.connector_id}>
          <div className="scenario">
            <div>
              <strong>{row.display_name}</strong>
              <div className="sub">{row.notes}</div>
              <div className="sub">{row.capabilities.join(" · ")}</div>
            </div>
            <div>
              <span className={`badge ${row.status}`}>{row.status}</span>
              <div className="sub">
                {row.last_heartbeat ? `Last pulse ${new Date(row.last_heartbeat).toLocaleString()}` : "No live pulse yet"}
              </div>
            </div>
          </div>
        </div>
      ))}
    </>
  );
}

function SettingsPage({ role, onError }: { role: string; onError: (message: string) => void }) {
  const [policy, setPolicy] = useState<OrgPolicy | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const admin = canAdmin(role);
  useEffect(() => {
    getOrgPolicy().then(setPolicy).catch((err: Error) => setError(err.message));
  }, []);
  if (!policy) return <p>{error || "Loading policy…"}</p>;
  const save = async () => {
    setBusy(true);
    setError("");
    try {
      const next = await patchOrgPolicy({
        approval_cost_threshold: policy.approval_cost_threshold,
        max_budget_overhead: policy.max_budget_overhead,
        allow_safety_stock_breach: policy.allow_safety_stock_breach,
      });
      setPolicy(next);
    } catch (err) {
      const message = (err as Error).message;
      setError(message);
      onError(message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <h1>Organization policy</h1>
      <p className="sub">HITL and budget rules that the optimizer reads. Numbers still come from engines, not the LLM.</p>
      {error && <p className="error">{error}</p>}
      {!admin && <p className="sub">Only admins can change policy. You are signed in as {role}.</p>}
      <div className="card">
        <div className="form-row">
          <div>
            <label>Approval cost threshold (USD)</label>
            <input
              type="number"
              disabled={!admin}
              value={policy.approval_cost_threshold}
              onChange={(event) => setPolicy({ ...policy, approval_cost_threshold: Number(event.target.value) })}
            />
          </div>
          <div>
            <label>Max budget overhead (USD)</label>
            <input
              type="number"
              disabled={!admin}
              value={policy.max_budget_overhead}
              onChange={(event) => setPolicy({ ...policy, max_budget_overhead: Number(event.target.value) })}
            />
          </div>
        </div>
        <label style={{ marginTop: 12 }}>
          <input
            type="checkbox"
            disabled={!admin}
            checked={policy.allow_safety_stock_breach}
            onChange={(event) => setPolicy({ ...policy, allow_safety_stock_breach: event.target.checked })}
            style={{ width: "auto", marginRight: 8 }}
          />
          Allow safety-stock breach on inventory reallocation
        </label>
        <div className="actions">
          <button className="btn primary" disabled={!admin || busy} onClick={save}>
            Save policy
          </button>
        </div>
      </div>
    </>
  );
}
