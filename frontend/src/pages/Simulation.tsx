import { useEffect, useState } from "react";
import { canOperate, getScenarios, runSimulation, type Scenario } from "../api";
import { Card, ErrorState } from "../ui/primitives";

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
  const allowed = canOperate(role);

  useEffect(() => {
    getScenarios().then(setScenarios).catch((err: Error) => setError(err.message));
  }, []);

  const run = async (payload: Record<string, unknown>) => {
    if (!allowed) {
      onError("Viewers cannot inject disruptions.");
      return;
    }
    setBusy("Analyzing disruption…");
    setError("");
    try {
      const detail = await runSimulation(payload);
      setBusy("");
      onOpen(detail.incident.incident_id);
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
          <p className="sub">Inject a scenario. A successful run opens the resulting incident so you can review impact and the AI plan.</p>
        </div>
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
      {busy && <Card title="Agent progress"><p>{busy}</p><p className="sub">Generating route alternatives… validating constraints… opening the incident…</p></Card>}
    </>
  );
}
