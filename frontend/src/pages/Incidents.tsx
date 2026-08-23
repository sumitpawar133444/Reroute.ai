import { useEffect, useMemo, useState, useCallback } from "react";
import { getIncidents, type Incident } from "../api";
import { money, relative, titleCase } from "../lib/format";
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

  const loadIncidents = useCallback(async () => {
    try {
      const params: Record<string, string | number | boolean> = {};
      if (status !== "ALL") params.status = status;
      if (severity !== "ALL") params.severity = severity;
      const data = await getIncidents(params);
      setRows(data);
    } catch (err: unknown) {
      setError((err as Error).message);
    } finally {
      setReady(true);
    }
  }, [status, severity]);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents]);

  const locations = useMemo(() => [...new Set(rows.map((row) => row.location).filter(Boolean))] as string[], [rows]);
  const types = useMemo(() => [...new Set(rows.map((row) => row.event_type).filter(Boolean))] as string[], [rows]);

  const filtered = rows.filter((row) => {
    const q = search.trim().toLowerCase();
    if (q && ![row.incident_id, row.location, row.event_type, row.status, row.severity].join(" ").toLowerCase().includes(q)) return false;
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
          <label className="filter-field">
            Search
            <input placeholder="Incident, location, type" value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
          <label className="filter-field">
            Severity
            <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
              <option value="ALL">All severities</option>
              {["CRITICAL", "HIGH", "MEDIUM", "LOW"].map((item) => <option key={item}>{item}</option>)}
            </select>
          </label>
          <label className="filter-field">
            Status
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="ALL">All statuses</option>
              {["OPEN", "PROCESSING", "AWAITING_APPROVAL", "APPROVED", "EXECUTED", "REJECTED", "FAILED", "ESCALATED"].map((item) => <option key={item}>{item}</option>)}
            </select>
          </label>
          <label className="filter-field">
            Location
            <select value={location} onChange={(event) => setLocation(event.target.value)}>
              <option value="ALL">All locations</option>
              {locations.map((item) => <option key={item}>{item}</option>)}
            </select>
          </label>
          <label className="filter-field">
            Scenario
            <select value={eventType} onChange={(event) => setEventType(event.target.value)}>
              <option value="ALL">All scenarios</option>
              {types.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}
            </select>
          </label>
          <label className="filter-field check">
            <span>SLA risk</span>
            <span className="filter-check">
              <input type="checkbox" checked={slaOnly} onChange={(event) => setSlaOnly(event.target.checked)} />
              At risk only
            </span>
          </label>
          <label className="filter-field">
            Min revenue
            <input placeholder="0" value={minRevenue} onChange={(event) => setMinRevenue(event.target.value)} />
          </label>
        </div>
        {!filtered.length ? (
          <EmptyState title={rows.length ? "No incidents match these filters" : "No incidents yet"} items={rows.length ? undefined : ["Run What-If Simulation to create the first disruption"]} />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Incident</th>
                  <th>Scenario</th>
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
                    <td>{titleCase(row.event_type)}</td>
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
