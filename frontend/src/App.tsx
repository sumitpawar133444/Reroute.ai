import { useEffect, useMemo, useState } from "react";
import {
  approve,
  getApprovals,
  getDashboard,
  getIncident,
  getIncidents,
  getScenarios,
  reject,
  runSimulation,
  type Approval,
  type Dashboard,
  type Incident,
  type IncidentDetail,
  type Scenario,
} from "./api";
import "./styles.css";

type View = "dashboard" | "incidents" | "approvals" | "simulate";

function money(value: number) {
  return `$${Math.round(value).toLocaleString()}`;
}

export function App() {
  const [view, setView] = useState<View>("dashboard");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  return (
    <div className="app">
      <nav className="nav">
        <div className="brand">REROUTE.<span>AI</span></div>
        <p className="sub" style={{ fontSize: 12, marginTop: 8 }}>
          Supply Chain Control Tower
        </p>
        {(["dashboard", "incidents", "approvals", "simulate"] as View[]).map((item) => (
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
      </nav>
      <main className="main">
        {selectedId ? (
          <IncidentDetailPage id={selectedId} onBack={() => setSelectedId(null)} />
        ) : view === "dashboard" ? (
          <DashboardPage onOpen={(id) => { setView("incidents"); setSelectedId(id); }} />
        ) : view === "incidents" ? (
          <IncidentsPage onOpen={setSelectedId} />
        ) : view === "approvals" ? (
          <ApprovalsPage onOpen={setSelectedId} />
        ) : (
          <SimulationPage onOpen={setSelectedId} />
        )}
      </main>
    </div>
  );
}

function DashboardPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [data, setData] = useState<Dashboard | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  useEffect(() => {
    const load = () => {
      getDashboard().then(setData).catch(() => undefined);
      getIncidents().then(setIncidents).catch(() => undefined);
    };
    load();
    const timer = setInterval(load, 4000);
    return () => clearInterval(timer);
  }, []);
  if (!data) return <p>Loading network…</p>;
  return (
    <>
      <h1>Control Tower</h1>
      <p className="sub">Live disruption posture across the seeded global network.</p>
      <div className="kpis">
        <div className="kpi"><div className="label">Active incidents</div><div className="value">{data.active_incidents}</div></div>
        <div className="kpi danger"><div className="label">Critical</div><div className="value">{data.critical_incidents}</div></div>
        <div className="kpi warn"><div className="label">Shipments at risk</div><div className="value">{data.shipments_at_risk}</div></div>
        <div className="kpi warn"><div className="label">Orders at risk</div><div className="value">{data.orders_at_risk}</div></div>
        <div className="kpi"><div className="label">Revenue exposure</div><div className="value">{money(data.revenue_exposure)}</div></div>
        <div className="kpi"><div className="label">Extra logistics</div><div className="value">{money(data.additional_logistics_cost)}</div></div>
        <div className="kpi danger"><div className="label">Pending approvals</div><div className="value">{data.pending_approvals}</div></div>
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
  useEffect(() => {
    getIncidents().then(setRows);
  }, []);
  return (
    <>
      <h1>Incidents</h1>
      <p className="sub">Every processed disruption with financial and SLA impact.</p>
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
              {event.output_summary ? ` — ${event.output_summary}` : ""}
              {event.reason ? ` (${event.reason})` : ""}
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}

function ApprovalsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<Approval[]>([]);
  const [error, setError] = useState("");
  const load = () => getApprovals().then(setRows);
  useEffect(() => {
    load();
  }, []);
  return (
    <>
      <h1>Pending approvals</h1>
      <p className="sub">High-cost or high-risk actions wait here. Nothing executes until a coordinator decides.</p>
      {error && <p className="error">{error}</p>}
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
                onClick={() => approve(row.approval_id).then(load).catch((err: Error) => setError(err.message))}
              >
                Approve
              </button>
              <button
                className="btn danger"
                onClick={() => reject(row.approval_id).then(load).catch((err: Error) => setError(err.message))}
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

function SimulationPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [location, setLocation] = useState("Singapore");
  const [duration, setDuration] = useState(48);
  const [type, setType] = useState("PORT_CLOSURE");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    getScenarios().then(setScenarios);
  }, []);
  const run = async (payload: Record<string, unknown>) => {
    setBusy(true);
    setError("");
    try {
      const detail = await runSimulation(payload);
      onOpen(detail.incident.incident_id);
    } catch (err) {
      setError((err as Error).message);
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
            <button className="btn primary" disabled={busy} onClick={() => run({ scenario: scenario.scenario_id })}>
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
            disabled={busy}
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
