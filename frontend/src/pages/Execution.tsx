import { useEffect, useMemo, useState } from "react";
import { getDecisions, getIncidents, type DecisionRecord, type Incident } from "../api";
import { money } from "../lib/format";
import { Badge, Card, EmptyState, ErrorState, Skeleton } from "../ui/primitives";

export function ExecutionPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [decisions, setDecisions] = useState<DecisionRecord[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    Promise.all([getDecisions(), getIncidents()])
      .then(([rows, incidentsRows]) => {
        setDecisions(rows);
        setIncidents(incidentsRows);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setReady(true));
  }, []);

  const grouped = useMemo(() => {
    const map = new Map<string, DecisionRecord[]>();
    for (const row of decisions) {
      const list = map.get(row.incident_id) || [];
      list.push(row);
      map.set(row.incident_id, list);
    }
    return [...map.entries()];
  }, [decisions]);

  if (!ready) return <Skeleton rows={6} />;
  if (error) return <ErrorState title="Unable to load execution" reason={error} />;

  const active = grouped.filter(([, rows]) => rows.some((row) => row.execution_status !== "EXECUTED" && row.approval_status !== "REJECTED"));
  const show = active.length ? active : grouped.slice(0, 8);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Execution</h1>
          <p className="sub">Optimizer decisions and simulated carrier/WMS updates. Progress is counted from decision execution_status.</p>
        </div>
      </div>
      {!show.length && <EmptyState title="No executions yet" items={["Approve an AI plan to create reroute decisions"]} />}
      {show.map(([incidentId, rows]) => {
        const done = rows.filter((row) => row.execution_status === "EXECUTED").length;
        const failed = rows.filter((row) => row.execution_status === "FAILED").length;
        const pending = rows.length - done - failed;
        const pct = rows.length ? Math.round((done / rows.length) * 100) : 0;
        const incident = incidents.find((row) => row.incident_id === incidentId);
        return (
          <Card key={incidentId} title={incidentId} eyebrow={incident?.status || "Decision set"} actions={<button className="btn ghost" type="button" onClick={() => onOpen(incidentId)}>Open</button>}>
            <p>{rows.length} shipments · {incident?.status === "EXECUTED" ? "Reroute complete" : "Rerouting"}</p>
            <div className="progress" aria-label={`Progress ${pct}%`}><span style={{ width: `${pct}%` }} /></div>
            <div className="metric-row"><span>Completed</span><strong>{done}</strong></div>
            <div className="metric-row"><span>In progress</span><strong>{pending}</strong></div>
            <div className="metric-row"><span>Failed</span><strong>{failed}</strong></div>
            <ul className="timeline">
              {rows.slice(0, 6).map((row) => (
                <li key={row.decision_id}>
                  <strong>{row.selected_mode || "HOLD"}</strong> {row.shipment_id} · {money(row.additional_cost)} · <Badge value={row.execution_status} />
                  <div className="sub">{row.recommended_action}</div>
                </li>
              ))}
            </ul>
          </Card>
        );
      })}
    </>
  );
}
