import { useEffect, useState } from "react";
import { getApprovals, getIncident, type Approval, type IncidentDetail } from "../api";
import { money } from "../lib/format";
import { modeSummary } from "../lib/status";
import { Card, EmptyState, ErrorState } from "../ui/primitives";

export function RecommendationsPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<Approval[]>([]);
  const [details, setDetails] = useState<Record<string, IncidentDetail>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    getApprovals()
      .then(async (list) => {
        const pending = list.filter((row) => row.status === "PENDING");
        setRows(pending);
        const entries = await Promise.all(pending.map(async (row) => [row.incident_id, await getIncident(row.incident_id)] as const));
        setDetails(Object.fromEntries(entries));
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  if (error) return <ErrorState title="Unable to load recommendations" reason={error} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Recommendations</h1>
          <p className="sub">Optimizer packages waiting on a human. Same objects as the approval queue.</p>
        </div>
      </div>
      {!rows.length && <EmptyState title="No recommendations waiting" items={["Run a simulation that exceeds policy to generate a HITL recommendation"]} />}
      {rows.map((row) => {
        const detail = details[row.incident_id];
        return (
          <Card key={row.approval_id} className="priority-card" title={row.incident_id} eyebrow="AI recommendation">
            <p>{detail ? modeSummary(detail.selected_actions) : row.recommended_action}</p>
            <div className="metric-row"><span>Cost</span><strong>{money(row.additional_cost)}</strong></div>
            <div className="metric-row"><span>SLA recovery</span><strong>{row.sla_recovery_pct}%</strong></div>
            <div className="metric-row"><span>Approval</span><strong>Required</strong></div>
            <div className="actions">
              <button className="btn primary" type="button" onClick={() => onOpen(row.incident_id)}>Review decision</button>
            </div>
          </Card>
        );
      })}
    </>
  );
}
