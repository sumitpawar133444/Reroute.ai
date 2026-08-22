import { useEffect, useMemo, useState } from "react";
import { getAudit, type AuditEvent } from "../api";
import { when } from "../lib/format";
import { Badge, Card, EmptyState, ErrorState, Skeleton } from "../ui/primitives";

export function AuditPage() {
  const [rows, setRows] = useState<AuditEvent[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [incident, setIncident] = useState("");
  const [actor, setActor] = useState("ALL");
  const [action, setAction] = useState("ALL");
  const [tool, setTool] = useState("ALL");

  const load = () => {
    getAudit()
      .then(setRows)
      .catch((err: Error) => setError(err.message))
      .finally(() => setReady(true));
  };

  useEffect(() => {
    load();
  }, []);

  const actors = useMemo(() => [...new Set(rows.map((row) => row.actor))], [rows]);
  const actions = useMemo(() => [...new Set(rows.map((row) => row.action))], [rows]);
  const tools = useMemo(() => [...new Set(rows.map((row) => row.tool_name).filter(Boolean))] as string[], [rows]);

  const filtered = rows.filter((row) => {
    if (incident && !(row.incident_id || "").toLowerCase().includes(incident.toLowerCase())) return false;
    if (actor !== "ALL" && row.actor !== actor) return false;
    if (action !== "ALL" && row.action !== action) return false;
    if (tool !== "ALL" && row.tool_name !== tool) return false;
    return true;
  });

  if (!ready) return <Skeleton rows={8} />;
  if (error) return <ErrorState title="Unable to load audit trail" reason={error} onRetry={load} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Audit trail</h1>
          <p className="sub">Every agent tool, constraint, approval, and execution event. Export can be added later without changing this schema.</p>
        </div>
      </div>
      <Card>
        <div className="filters">
          <input placeholder="Incident" value={incident} onChange={(event) => setIncident(event.target.value)} />
          <select value={actor} onChange={(event) => setActor(event.target.value)} aria-label="Actor">
            <option value="ALL">All actors</option>
            {actors.map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={action} onChange={(event) => setAction(event.target.value)} aria-label="Action">
            <option value="ALL">All actions</option>
            {actions.map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={tool} onChange={(event) => setTool(event.target.value)} aria-label="Tool">
            <option value="ALL">All tools</option>
            {tools.map((item) => <option key={item}>{item}</option>)}
          </select>
        </div>
        {!filtered.length ? (
          <EmptyState title="No audit events match" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Incident</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Tool</th>
                  <th>Result</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => (
                  <tr key={row.audit_id}>
                    <td>{when(row.timestamp)}</td>
                    <td>{row.incident_id || "—"}</td>
                    <td>{row.actor}</td>
                    <td>{row.action.replaceAll("_", " ")}</td>
                    <td>{row.tool_name || "—"}</td>
                    <td>{row.output_summary || row.reason || "—"}</td>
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
