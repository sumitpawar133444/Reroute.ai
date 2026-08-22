import { useEffect, useMemo, useState } from "react";
import { getApprovals, getIncident, type Approval, type IncidentDetail } from "../api";
import { money, relative, titleCase } from "../lib/format";
import { confidenceFromRoutes, LIFECYCLE, lifecycleIndex, modeSummary, planComparison, whyFactors } from "../lib/status";
import { Badge, Card, ErrorState, Kpi } from "../ui/primitives";

export function IncidentWorkspace({
  id,
  role,
  canDecide,
  onBack,
  onApprove,
  onReject,
  onError,
}: {
  id: string;
  role: string;
  canDecide: boolean;
  onBack: () => void;
  onApprove: (approvalId: string) => Promise<void>;
  onReject: (approvalId: string) => Promise<void>;
  onError: (message: string) => void;
}) {
  const [detail, setDetail] = useState<IncidentDetail | null>(null);
  const [approval, setApproval] = useState<Approval | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [tab, setTab] = useState<"shipments" | "orders" | "inventory">("shipments");

  const load = () => {
    getIncident(id)
      .then(async (row) => {
        setDetail(row);
        const queue = await getApprovals();
        setApproval(queue.find((item) => item.incident_id === id && item.status === "PENDING") || null);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 4000);
    return () => window.clearInterval(timer);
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

  if (!detail) return error ? <ErrorState title="Unable to load incident" reason={error} onRetry={load} /> : <p className="sub">Analyzing disruption…</p>;

  const step = lifecycleIndex(detail);
  const comparison = planComparison(detail);
  const confidence = confidenceFromRoutes(detail.route_options);
  const needsApproval = Boolean(detail.approval?.required && approval);
  const firstShipment = [...grouped.keys()][0];
  const firstOptions = firstShipment ? grouped.get(firstShipment) || [] : [];

  return (
    <>
      <button className="btn ghost" type="button" onClick={onBack}>← Incidents</button>
      <div className="page-head">
        <div>
          <p className="eyebrow">{detail.incident.incident_id}</p>
          <h1>{titleCase(detail.event.event_type)} · {detail.event.location}</h1>
          <p className="sub">
            Detected {relative(detail.incident.created_at)} · Expected duration {detail.event.expected_duration_hours}h · {detail.event.description}
          </p>
        </div>
        <Badge value={detail.incident.severity} label={`${detail.incident.severity}`} />
      </div>
      <div className="lifecycle" aria-label="Incident lifecycle">
        {LIFECYCLE.map((item, index) => (
          <span
            key={item}
            className={`life-step ${index < step ? "done" : ""} ${index === step ? "current" : ""}`}
            aria-current={index === step ? "step" : undefined}
          >
            {item}
          </span>
        ))}
      </div>
      <div className="kpis">
        <Kpi label="Revenue at risk" value={money(detail.impact.revenue_exposure)} tone="danger" />
        <Kpi label="Shipments" value={detail.impact.affected_shipments} />
        <Kpi label="Orders" value={detail.impact.affected_orders} />
        <Kpi label="Customers" value={detail.impact.affected_customers} />
        <Kpi label="SLA at risk" value={detail.impact.sla_at_risk} tone="warn" />
        <Kpi label="Additional cost" value={money(detail.additional_cost)} tone="warn" />
      </div>
      <div className="layout-12">
        <Card eyebrow="AI recommendation" title={modeSummary(detail.selected_actions)}>
          <div className="metric-row"><span>Expected SLA recovery</span><strong>{detail.approval?.sla_recovery_pct ?? "—"}%</strong></div>
          <div className="metric-row"><span>Additional cost</span><strong>{money(detail.additional_cost)}</strong></div>
          <div className="metric-row"><span>Risk</span><strong>{detail.risk_level || "—"}</strong></div>
          <div className="metric-row"><span>Confidence</span><strong>{confidence.score}% {confidence.label}</strong></div>
          <div className="metric-row"><span>Approval</span><strong>{detail.approval?.required ? "Required" : "Not required"}</strong></div>
          <p className="sub">{detail.approval?.reasons?.join(" · ") || "Within automatic-execution policy."}</p>
          <div className="actions">
            <button
              className="btn primary"
              type="button"
              disabled={!needsApproval || !canDecide || busy !== ""}
              onClick={() => {
                if (!approval) return;
                setBusy("Waiting for approval…");
                onApprove(approval.approval_id).catch((err: Error) => onError(err.message)).finally(() => setBusy(""));
              }}
            >
              {busy || "Review & approve AI plan"}
            </button>
            <button
              className="btn danger"
              type="button"
              disabled={!needsApproval || !canDecide}
              onClick={() => {
                if (!approval) return;
                onReject(approval.approval_id).catch((err: Error) => onError(err.message));
              }}
            >
              Reject
            </button>
          </div>
          {!canDecide && <p className="sub">Signed in as {role}. Approvals require coordinator or admin.</p>}
          {detail.approval?.required && !approval && detail.incident.status !== "AWAITING_APPROVAL" && (
            <p className="sub">This decision is no longer waiting in the approval queue.</p>
          )}
        </Card>
        <Card title="Why this decision?">
          <ul className="factor">
            {whyFactors(detail).map((item) => <li key={item}>{item}</li>)}
          </ul>
          <p className="sub">Decision factors, constraints, and tool results. Not model chain-of-thought.</p>
        </Card>
      </div>
      <Card title={`Route comparison${firstShipment ? ` · ${firstShipment}` : ""}`} eyebrow="All four modes from the routing engine">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Mode</th>
                <th>Cost</th>
                <th>ETA</th>
                <th>SLA</th>
                <th>Risk</th>
                <th>Capacity</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {firstOptions.map((row) => (
                <tr key={row.mode} className={row.selected ? "selected-row" : ""}>
                  <td>
                    <strong>{row.mode}</strong>
                    {row.selected ? <span className="pick-tag">Selected</span> : null}
                  </td>
                  <td>{money(row.cost)}</td>
                  <td>{row.duration_hours}h</td>
                  <td className={row.sla_compliant ? "pass" : "fail"}>{row.sla_compliant ? "PASS" : "FAIL"}</td>
                  <td>{row.risk_score.toFixed(2)}</td>
                  <td>{row.capacity_available === false ? "Limited" : "Available"}</td>
                  <td>
                    {row.selected ? "Recommended" : row.rejection_reasons?.[0] ? "Rejected" : row.status}
                    {row.rejection_reasons?.[0] ? ` — ${row.rejection_reasons[0].message}` : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="sub">Rejected modes show the first constraint reason from the engine.</p>
      </Card>
      <div className="grid-2">
        <Card title="AI decision timeline">
          <ul className="timeline">
            {detail.audit.map((event) => (
              <li key={event.audit_id}>
                <strong>{new Date(event.timestamp).toLocaleTimeString()}</strong> {event.action.replaceAll("_", " ")}
                {event.output_summary ? ` — ${event.output_summary}` : ""}
                {event.tool_name ? ` · ${event.tool_name}` : ""}
              </li>
            ))}
          </ul>
        </Card>
        <Card title="AI decision confidence" eyebrow="From data completeness, not the LLM">
          <p><strong>{confidence.score}% {confidence.label}</strong></p>
          <ul className="factor">
            {confidence.factors.map((item) => <li key={item}>{item}</li>)}
            {confidence.missing.map((item) => <li key={item} className="missing">{item} missing — human review recommended</li>)}
          </ul>
        </Card>
      </div>
      <Card title="Plan comparison" eyebrow="Composed from this incident’s route_options">
        <div className="table-wrap">
          <table className="compare">
            <thead>
              <tr>
                <th></th>
                <th>Do nothing</th>
                <th>AI plan</th>
                <th>Rail-only feasible</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Revenue at risk (current)</td>
                <td>{money(comparison.doNothing.revenue)}</td>
                <td>{money(comparison.ai.revenue)}</td>
                <td>{money(comparison.doNothing.revenue)}</td>
              </tr>
              <tr>
                <td>SLA recovery</td>
                <td>0%</td>
                <td>{comparison.ai.sla}%</td>
                <td>{comparison.rail.sla}%</td>
              </tr>
              <tr>
                <td>Extra cost</td>
                <td>$0</td>
                <td>{money(comparison.ai.cost)}</td>
                <td>{money(comparison.rail.cost)}</td>
              </tr>
              <tr>
                <td>Risk / coverage</td>
                <td>{comparison.doNothing.risk}</td>
                <td>{comparison.ai.risk}</td>
                <td>{comparison.rail.feasible}/{comparison.rail.count} shipments</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="sub">Post-execution remaining revenue is not estimated. Approve still executes the optimizer’s selected plan.</p>
      </Card>
      <Card
        title="Affected network"
        actions={
          <div className="seg" role="tablist" aria-label="Affected network">
            {(["shipments", "orders", "inventory"] as const).map((item) => (
              <button
                key={item}
                className={`seg-btn ${tab === item ? "active" : ""}`}
                type="button"
                role="tab"
                aria-selected={tab === item}
                onClick={() => setTab(item)}
              >
                {item}
              </button>
            ))}
          </div>
        }
      >
        {tab === "shipments" && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Shipment</th>
                  <th>Customer</th>
                  <th>Origin</th>
                  <th>Destination</th>
                  <th>Mode</th>
                  <th>SLA</th>
                </tr>
              </thead>
              <tbody>
                {detail.shipments.map((row) => (
                  <tr key={row.shipment_id}>
                    <td>{row.shipment_id}</td>
                    <td>{row.customer_name}</td>
                    <td>{row.origin}</td>
                    <td>{row.destination}</td>
                    <td>{row.transport_mode}</td>
                    <td className={row.sla_at_risk ? "fail" : "pass"}>{row.sla_at_risk ? "AT RISK" : "OK"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {tab === "orders" && <p className="sub">Orders: {detail.order_ids.join(", ") || "None"} · Customers: {detail.customer_ids.join(", ") || "None"}</p>}
        {tab === "inventory" && (
          detail.inventory_plan ? (
            <div>
              <p className="sub">Required {detail.inventory_plan.total_required} · Allocated {detail.inventory_plan.total_allocated}</p>
              {detail.inventory_plan.products.map((product) => (
                <div key={product.product_id} className="scenario">
                  <div>
                    <strong>{product.product_name}</strong>
                    <div className="sub">{product.transfers.map((row) => `${row.quantity} from ${row.from_warehouse_name}`).join(" · ")}</div>
                  </div>
                  <div>{money(product.transfers.reduce((sum, row) => sum + row.transfer_cost, 0))}</div>
                </div>
              ))}
            </div>
          ) : (
            <p className="sub">No inventory reallocation on this incident. Warehouses: {detail.warehouse_ids.join(", ") || "n/a"}</p>
          )
        )}
      </Card>
      {busy && <p className="sub">{busy}</p>}
    </>
  );
}
