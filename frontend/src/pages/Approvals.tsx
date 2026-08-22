import { useEffect, useState } from "react";
import { canApprove, getApprovals, getIncident, type Approval, type IncidentDetail } from "../api";
import { money } from "../lib/format";
import { modeSummary, planComparison } from "../lib/status";
import { Badge, Card, EmptyState, ErrorState } from "../ui/primitives";

export function ApprovalsPage({
  role,
  onOpen,
  onApprove,
  onReject,
}: {
  role: string;
  onOpen: (id: string) => void;
  onApprove: (id: string) => Promise<void>;
  onReject: (id: string) => Promise<void>;
}) {
  const [rows, setRows] = useState<Approval[]>([]);
  const [details, setDetails] = useState<Record<string, IncidentDetail>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const allowed = canApprove(role);

  const load = () => {
    getApprovals()
      .then(async (list) => {
        setRows(list);
        const pending = list.filter((row) => row.status === "PENDING");
        const entries = await Promise.all(pending.map(async (row) => [row.incident_id, await getIncident(row.incident_id)] as const));
        setDetails(Object.fromEntries(entries));
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const pending = rows.filter((row) => row.status === "PENDING");

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Approvals</h1>
          <p className="sub">High-cost or high-risk actions wait here. Nothing executes until a coordinator decides.</p>
        </div>
      </div>
      {error && <ErrorState title="Unable to load approvals" reason={error} onRetry={load} />}
      {!allowed && <p className="sub">Your role can view the queue but cannot approve or reject.</p>}
      {!pending.length && <EmptyState title="No pending decisions" items={["No approvals waiting", "Network plans within policy execute without this queue"]} />}
      {pending.map((row) => {
        const detail = details[row.incident_id];
        const compare = detail ? planComparison(detail) : null;
        return (
          <Card key={row.approval_id} className="priority-card" eyebrow="Pending decision" title={row.incident_id}>
            <p>{row.recommended_action}</p>
            <div className="metric-row"><span>AI recommendation</span><strong>{detail ? modeSummary(detail.selected_actions) : row.recommended_action}</strong></div>
            <div className="metric-row"><span>Cost</span><strong>{money(row.additional_cost)}</strong></div>
            <div className="metric-row"><span>SLA recovery</span><strong>{row.sla_recovery_pct}%</strong></div>
            <div className="metric-row"><span>Risk</span><strong>{row.risk_level}</strong></div>
            <p className="sub">{row.reason}</p>
            {compare && (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Alternative</th>
                      <th>Extra cost</th>
                      <th>SLA recovery</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="selected-row">
                      <td>AI plan</td>
                      <td>{money(compare.ai.cost)}</td>
                      <td>{compare.ai.sla}%</td>
                      <td>Recommended</td>
                    </tr>
                    <tr>
                      <td>Rail only (feasible)</td>
                      <td>{money(compare.rail.cost)}</td>
                      <td>{compare.rail.sla}%</td>
                      <td>{compare.rail.feasible}/{compare.rail.count} shipments</td>
                    </tr>
                    <tr>
                      <td>Do nothing</td>
                      <td>$0</td>
                      <td>0%</td>
                      <td>Reject keeps current plan</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
            <div className="actions">
              <button className="btn ghost" type="button" onClick={() => onOpen(row.incident_id)}>Details</button>
              <button
                className="btn primary"
                disabled={!allowed || busy !== ""}
                onClick={() => {
                  setBusy("Executing reroute…");
                  onApprove(row.approval_id).catch(() => undefined).finally(() => setBusy(""));
                }}
              >
                Approve AI plan
              </button>
              <button className="btn ghost" type="button" disabled title="Planner alternatives are compared here. Execution uses the optimizer’s selected plan.">
                Choose alternative
              </button>
              <button className="btn ghost" type="button" onClick={() => onOpen(row.incident_id)}>Modify</button>
              <button
                className="btn danger"
                disabled={!allowed}
                onClick={() => onReject(row.approval_id).catch(() => undefined)}
              >
                Reject
              </button>
            </div>
            {busy && <p className="sub">{busy}</p>}
            <Badge value={row.risk_level} />
          </Card>
        );
      })}
    </>
  );
}
