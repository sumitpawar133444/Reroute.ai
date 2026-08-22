import { useEffect, useMemo, useState } from "react";
import { getIncidents, type Incident } from "../api";
import { money, relative } from "../lib/format";
import { aiStatus } from "../lib/status";
import { Badge, Card, EmptyState, ErrorState, Skeleton } from "../ui/primitives";

export function IncidentsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("ALL");
  const [status, setStatus] = useState("ALL");
  const [location, setLocation] = useState("ALL");
  const [eventType, setEventType] = useState("ALL");
  const [slaOnly, setSlaOnly] = useState(false);
  const [minRevenue, setMinRevenue] = useState("");

  useEffect(() => {
    getIncidents()
      .then(setRows)
      .catch((err: Error) => setError(err.message))
      .finally(() => setReady(true));
  }, []);

  const locations = useMemo(() => [...new Set(rows.map((row) => row.location).filter(Boolean))] as string[], [rows]);
  const types = useMemo(() => [...new Set(rows.map((row) => row.event_type).filter(Boolean))] as string[], [rows]);

  const filtered = rows.filter((row) => {
    const q = search.trim().toLowerCase();
    if (q && ![row.incident_id, row.location, row.event_type, row.status, row.severity].join(" ").toLowerCase().includes(q)) return false;
    if (severity !== "ALL" && row.severity !== severity) return false;
    if (status !== "ALL" && row.status !== status) return false;
    if (location !== "ALL" && row.location !== location) return false;
    if (eventType !== "ALL" && row.event_type !== eventType) return false;
    if (slaOnly && row.sla_at_risk <= 0) return false;
    if (minRevenue && row.revenue_exposure < Number(minRevenue)) return false;
    return true;
  });

  if (!ready) return <Skeleton rows={8} />;
  if (error) return <ErrorState title="Unable to load incidents" reason={error} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Incidents</h1>
          <p className="sub">Every processed disruption with financial and SLA impact from the engines.</p>
        </div>
      </div>
      <Card>
        <div className="filters">
          <input placeholder="Search incident, location, type" value={search} onChange={(event) => setSearch(event.target.value)} />
          <select value={severity} onChange={(event) => setSeverity(event.target.value)} aria-label="Severity">
            <option value="ALL">All severities</option>
            {["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Status">
            <option value="ALL">All statuses</option>
            {["OPEN", "PROCESSING", "AWAITING_APPROVAL", "APPROVED", "EXECUTED", "REJECTED", "FAILED", "ESCALATED"].map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={location} onChange={(event) => setLocation(event.target.value)} aria-label="Location">
            <option value="ALL">All locations</option>
            {locations.map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={eventType} onChange={(event) => setEventType(event.target.value)} aria-label="Event type">
            <option value="ALL">All event types</option>
            {types.map((item) => <option key={item}>{item}</option>)}
          </select>
          <label style={{ display: "flex", alignItems: "center", gap: 6, margin: 0 }}>
            <input type="checkbox" checked={slaOnly} onChange={(event) => setSlaOnly(event.target.checked)} style={{ width: "auto" }} />
            SLA risk
          </label>
          <input placeholder="Min revenue at risk" value={minRevenue} onChange={(event) => setMinRevenue(event.target.value)} />
        </div>
        {!filtered.length ? (
          <EmptyState title={rows.length ? "No incidents match these filters" : "No incidents yet"} items={rows.length ? undefined : ["Run What-If Simulation to create the first disruption"]} />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Incident</th>
                  <th>Severity</th>
                  <th>Location</th>
                  <th>Detected</th>
                  <th>Shipments</th>
                  <th>Orders</th>
                  <th>Revenue at risk</th>
                  <th>SLA risk</th>
                  <th>AI status</th>
                  <th>Approval</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => (
                  <tr key={row.incident_id} className="clickable" onClick={() => onOpen(row.incident_id)}>
                    <td>{row.incident_id}</td>
                    <td><Badge value={row.severity} /></td>
                    <td>{row.location || "—"}</td>
                    <td>{relative(row.created_at)}</td>
                    <td>{row.affected_shipment_count}</td>
                    <td>{row.affected_order_count}</td>
                    <td>{money(row.revenue_exposure)}</td>
                    <td>{row.sla_at_risk}</td>
                    <td>{aiStatus(row.status)}</td>
                    <td>{row.status === "AWAITING_APPROVAL" || row.status === "ESCALATED" ? "Required" : row.status === "APPROVED" || row.status === "EXECUTED" ? "Complete" : "—"}</td>
                    <td><Badge value={row.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
