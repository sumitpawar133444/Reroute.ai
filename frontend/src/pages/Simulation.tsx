import { useEffect, useState } from "react";
import { canOperate, getDashboard, getScenarios, runSimulation, type Dashboard, type IncidentDetail, type Scenario } from "../api";
import { money } from "../lib/format";
import { modeSummary } from "../lib/status";
import { Card, ErrorState, Kpi } from "../ui/primitives";

export function SimulationPage({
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
  const [severity, setSeverity] = useState("CRITICAL");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [before, setBefore] = useState<Dashboard | null>(null);
  const [after, setAfter] = useState<Dashboard | null>(null);
  const [result, setResult] = useState<IncidentDetail | null>(null);
  const allowed = canOperate(role);

  useEffect(() => {
    getScenarios().then(setScenarios).catch((err: Error) => setError(err.message));
  }, []);

  const run = async (payload: Record<string, unknown>) => {
    if (!allowed) {
      onError("Viewers cannot inject disruptions.");
      return;
    }
    setBusy("Capturing baseline…");
    setError("");
    try {
      const snapshot = await getDashboard();
      setBefore(snapshot);
      setBusy("Analyzing disruption…");
      const detail = await runSimulation(payload);
      setBusy("Finding affected shipments…");
      const next = await getDashboard();
      setAfter(next);
      setResult(detail);
      setBusy("");
    } catch (err) {
      setError((err as Error).message);
      onError((err as Error).message);
      setBusy("");
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>What-if simulation</h1>
          <p className="sub">Inject a scenario. Before/after KPIs are two real dashboard snapshots. Duplicate events reuse the existing incident.</p>
        </div>
        <span className="demo-chip">Simulation mode</span>
      </div>
      {error && <ErrorState title="Simulation failed" reason={error} />}
      <div className="grid-2">
        <Card title="Scenarios">
          {scenarios.map((scenario) => (
            <div className="scenario" key={scenario.scenario_id}>
              <div>
                <strong>{scenario.name}</strong>
                <div className="sub">{scenario.description}</div>
                <div className="sub">{scenario.location} · {scenario.expected_duration_hours}h · {scenario.event_type.replaceAll("_", " ")}</div>
              </div>
              <button className="btn primary" disabled={Boolean(busy) || !allowed} onClick={() => run({ scenario: scenario.scenario_id })}>
                Run simulation
              </button>
            </div>
          ))}
        </Card>
        <Card title="Custom disruption">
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
              <select value={location} onChange={(event) => setLocation(event.target.value)}>
                {["Singapore", "Dubai", "Shanghai", "Mumbai", "Colombo", "Rotterdam", "Frankfurt"].map((item) => <option key={item}>{item}</option>)}
              </select>
            </div>
            <div>
              <label>Duration (hours)</label>
              <input type="number" value={duration} onChange={(event) => setDuration(Number(event.target.value))} />
            </div>
            <div>
              <label>Severity hint</label>
              <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
                <option>CRITICAL</option>
                <option>HIGH</option>
                <option>MEDIUM</option>
                <option>LOW</option>
              </select>
            </div>
          </div>
          <p className="sub">Severity is accepted by the API as a hint. Final severity still comes from the scoring engine.</p>
          <div className="actions">
            <button
              className="btn primary"
              disabled={Boolean(busy) || !allowed}
              onClick={() =>
                run({
                  event_type: type,
                  location,
                  expected_duration_hours: duration,
                  description: `Simulated ${type} at ${location} for ${duration}h`,
                  severity,
                })
              }
            >
              Run simulation
            </button>
          </div>
        </Card>
      </div>
      {busy && <Card title="Agent progress"><p>{busy}</p><p className="sub">Generating route alternatives… validating constraints… optimizing response…</p></Card>}
      {before && after && (
        <div className="grid-2">
          <Card title="Before">
            <Kpi label="Network health" value={`${before.network_health_pct}%`} />
            <div className="metric-row"><span>Shipments at risk</span><strong>{before.shipments_at_risk}</strong></div>
            <div className="metric-row"><span>Revenue at risk</span><strong>{money(before.revenue_exposure)}</strong></div>
            <div className="metric-row"><span>Critical incidents</span><strong>{before.critical_incidents}</strong></div>
          </Card>
          <Card title="After disruption">
            <Kpi label="Network health" value={`${after.network_health_pct}%`} tone="warn" />
            <div className="metric-row"><span>Shipments at risk</span><strong>{after.shipments_at_risk}</strong></div>
            <div className="metric-row"><span>Revenue at risk</span><strong>{money(after.revenue_exposure)}</strong></div>
            <div className="metric-row"><span>Critical incidents</span><strong>{after.critical_incidents}</strong></div>
            <div className="metric-row"><span>SLA at risk (orders)</span><strong>{after.orders_at_risk}</strong></div>
          </Card>
        </div>
      )}
      {result && (
        <Card className="priority-card" eyebrow={result.duplicate ? "Existing incident (duplicate event)" : "AI response"} title={modeSummary(result.selected_actions)}>
          <div className="metric-row"><span>SLA recovery</span><strong>{result.approval?.sla_recovery_pct ?? "—"}%</strong></div>
          <div className="metric-row"><span>Incremental cost</span><strong>{money(result.additional_cost)}</strong></div>
          <div className="metric-row"><span>Risk</span><strong>{result.risk_level || "—"}</strong></div>
          <div className="metric-row"><span>Approval</span><strong>{result.approval?.required ? "Required" : "Not required"}</strong></div>
          {result.inventory_plan && (
            <div className="metric-row"><span>Inventory reallocation</span><strong>{result.inventory_plan.products.length} products</strong></div>
          )}
          <div className="actions">
            <button className="btn primary" type="button" onClick={() => onOpen(result.incident.incident_id)}>
              Review decision
            </button>
          </div>
        </Card>
      )}
    </>
  );
}
