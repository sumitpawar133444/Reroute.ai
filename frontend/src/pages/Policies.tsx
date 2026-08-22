import { useEffect, useState } from "react";
import { canAdmin, getOrgPolicy, patchOrgPolicy, type OrgPolicy } from "../api";
import { money } from "../lib/format";
import { Card, ErrorState, Skeleton } from "../ui/primitives";

export function PoliciesPage({ role, onError }: { role: string; onError: (message: string) => void }) {
  const [policy, setPolicy] = useState<OrgPolicy | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const admin = canAdmin(role);

  useEffect(() => {
    getOrgPolicy().then(setPolicy).catch((err: Error) => setError(err.message));
  }, []);

  if (!policy) return error ? <ErrorState title="Unable to load policy" reason={error} /> : <Skeleton />;

  const save = async () => {
    setBusy(true);
    setError("");
    try {
      setPolicy(
        await patchOrgPolicy({
          approval_cost_threshold: policy.approval_cost_threshold,
          max_budget_overhead: policy.max_budget_overhead,
          allow_safety_stock_breach: policy.allow_safety_stock_breach,
        })
      );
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
      <div className="page-head">
        <div>
          <h1>Policies</h1>
          <p className="sub">HITL and budget rules the optimizer reads. Numbers still come from engines, not the LLM.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {!admin && <p className="sub">Only admins can change policy. You are signed in as {role}.</p>}
      <div className="grid-2">
        <Card title="Approval policies">
          <div className="metric-row"><span>Cost above threshold</span><strong>Human approval · {money(policy.approval_cost_threshold)}</strong></div>
          <div className="metric-row"><span>High / critical risk</span><strong>Human approval</strong></div>
          <div className="metric-row"><span>Exactly at threshold</span><strong>Does not trip cost-based HITL</strong></div>
        </Card>
        <Card title="Optimization policies">
          <div className="metric-row"><span>Critical customer</span><strong>Prioritize SLA</strong></div>
          <div className="metric-row"><span>High priority</span><strong>Balance SLA + cost</strong></div>
          <div className="metric-row"><span>Standard</span><strong>Prioritize cost</strong></div>
          <p className="sub">Weights live in the optimizer. This table describes the active behavior.</p>
        </Card>
      </div>
      <Card title="Inventory policies">
        <div className="metric-row">
          <span>Safety stock</span>
          <strong>{policy.allow_safety_stock_breach ? "May be breached on reallocation" : "Cannot be breached automatically"}</strong>
        </div>
        <div className="metric-row"><span>Budget cap</span><strong>{money(policy.max_budget_overhead)}</strong></div>
      </Card>
      <Card title="Active policy values">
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
      </Card>
    </>
  );
}
