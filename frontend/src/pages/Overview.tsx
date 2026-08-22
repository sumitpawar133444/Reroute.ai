import { useEffect, useMemo, useState } from "react";
import {
  getAudit,
  getConnectors,
  getDashboard,
  getIncident,
  getIncidents,
  getNetwork,
  getNotifications,
  type AuditEvent,
  type Connector,
  type Dashboard,
  type Incident,
  type IncidentDetail,
  type NetworkSnapshot,
  type AppNotification,
} from "../api";
import { clock, money, relative } from "../lib/format";
import { nodeState } from "../lib/health";
import { aiStatus, isOpenIncident, modeSummary, priorityIncident } from "../lib/status";
import { Badge, Card, EmptyState, ErrorState, Kpi, Skeleton } from "../ui/primitives";
import type { View } from "../types";

export function OverviewPage({
  executive,
  onOpen,
  onNavigate,
}: {
  executive: boolean;
  onOpen: (id: string) => void;
  onNavigate: (view: View) => void;
}) {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [network, setNetwork] = useState<NetworkSnapshot | null>(null);
  const [notifications, setNotifications] = useState<AppNotification[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [connectors, setConnectors] = useState<Connector[]>([]);
  const [priority, setPriority] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState("");

  const load = () => {
    Promise.all([getDashboard(), getIncidents(), getNetwork(), getNotifications(), getAudit(), getConnectors()])
      .then(async ([dash, rows, net, notes, events, adapters]) => {
        setDashboard(dash);
        setIncidents(rows);
        setNetwork(net);
        setNotifications(notes);
        setAudit(events);
        setConnectors(adapters);
        const top = priorityIncident(rows);
        if (top) setPriority(await getIncident(top.incident_id));
        else setPriority(null);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
    const onFocus = () => load();
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, []);

  const healthClass =
    (dashboard?.network_health_pct ?? 100) >= 90 ? "health-ok" : (dashboard?.network_health_pct ?? 100) >= 75 ? "health-warn" : "health-bad";
  const stale = connectors.find((row) => {
    if (!row.last_heartbeat) return false;
    return Date.now() - new Date(row.last_heartbeat).getTime() > 30 * 60 * 1000;
  });
  const nodes = useMemo(() => {
    if (!network) return [];
    return [...network.nodes].sort((a, b) => {
      const rank = { DISRUPTED: 0, ELEVATED: 1, WATCH: 2, HEALTHY: 3 };
      return rank[nodeState(a, incidents)] - rank[nodeState(b, incidents)];
    });
  }, [network, incidents]);

  if (!dashboard) {
    return error ? <ErrorState title="Unable to load overview" reason={error} onRetry={load} /> : <Skeleton rows={8} />;
  }

  const openCritical = incidents.filter((row) => isOpenIncident(row) && row.severity === "CRITICAL").length;
  const slaLikely = dashboard.shipments_at_risk;
  const pending = dashboard.pending_approvals;
  const activity = {
    monitored: dashboard.in_transit + dashboard.delivered_last_90d,
    disruptions: incidents.length,
    approvals: pending,
    executed: dashboard.executed_incidents,
  };

  if (executive) {
    return (
      <>
        <div className="page-head">
          <div>
            <p className="eyebrow">Executive summary</p>
            <h1>Supply chain executive summary</h1>
            <p className="sub">{dashboard.corridor}. Values are current engine totals, not forecasts.</p>
          </div>
          <div className="actions" style={{ marginTop: 0 }}>
            <button className="btn ghost" type="button" onClick={() => onNavigate("analytics")}>
              Open analytics
            </button>
            <span className="demo-chip">Demo environment</span>
          </div>
        </div>
        <div className="kpis">
          <Kpi label="Network health" value={`${dashboard.network_health_pct}%`} tone="ok" hint="Computed from delayed share and open incidents" />
          <Kpi label="Revenue at risk" value={money(dashboard.revenue_exposure)} tone="danger" />
          <Kpi label="SLA exposure" value={money(dashboard.sla_penalty_exposure)} tone="warn" />
          <Kpi label="Emergency logistics" value={money(dashboard.additional_logistics_cost)} />
          <Kpi label="AI executions" value={dashboard.executed_incidents} tone="ai" />
          <Kpi label="Human approvals pending" value={dashboard.pending_approvals} tone="warn" />
        </div>
        <div className="grid-2">
          <Card title="Current exposure" eyebrow="Business value">
            <div className="metric-row"><span>Revenue currently at risk</span><strong>{money(dashboard.revenue_exposure)}</strong></div>
            <div className="metric-row"><span>SLA penalty exposure</span><strong>{money(dashboard.sla_penalty_exposure)}</strong></div>
            <div className="metric-row"><span>Extra logistics on active plans</span><strong>{money(dashboard.additional_logistics_cost)}</strong></div>
            <div className="metric-row"><span>Active incidents</span><strong>{dashboard.active_incidents}</strong></div>
            <p className="sub">Resolved-incident “protection” is not shown — the API does not store a protected-revenue ledger.</p>
          </Card>
          <Card title="Major risks">
            {incidents.filter(isOpenIncident).slice(0, 5).map((row) => (
              <button key={row.incident_id} className="scenario" onClick={() => onOpen(row.incident_id)}>
                <div>
                  <strong>{row.incident_id}</strong>
                  <div className="sub">{row.location || row.event_type || row.status}</div>
                </div>
                <div>{money(row.revenue_exposure)}</div>
              </button>
            ))}
            {!incidents.filter(isOpenIncident).length && <EmptyState title="No active critical incidents" items={["No open disruptions", "No pending approvals"]} />}
          </Card>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">Control tower</p>
          <h1>Overview</h1>
          <p className="sub">Detect, measure impact, recommend, approve, execute. This desk sits above WMS/TMS — it does not replace them.</p>
        </div>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn ghost" type="button" onClick={() => onNavigate("analytics")}>
            Open analytics
          </button>
          <span className="demo-chip">Simulation mode</span>
        </div>
      </div>
      {error && <ErrorState title="Refresh failed" reason={error} onRetry={load} />}
      <div className="kpis">
        <Kpi label="Network health" value={`${dashboard.network_health_pct}%`} tone="ok" hint="Delayed/blocked share + critical incidents" />
        <Kpi label="Revenue at risk" value={money(dashboard.revenue_exposure)} tone="danger" />
        <Kpi label="Shipments at risk" value={dashboard.shipments_at_risk} tone="warn" />
        <Kpi label="Critical incidents" value={dashboard.critical_incidents} tone="danger" />
        <Kpi label="SLA exposure" value={money(dashboard.sla_penalty_exposure)} tone="warn" />
        <Kpi label="Pending approvals" value={dashboard.pending_approvals} tone="warn" />
      </div>
      <div className="layout-12">
        <Card
          className="priority-card"
          eyebrow="AI recommendation"
          title={priority ? `${priority.event.location}: ${priority.event.event_type.replaceAll("_", " ")}` : "No active recommendation"}
          actions={priority ? <Badge value={priority.incident.severity} /> : null}
        >
          {priority ? (
            <>
              <p className="sub">
                {priority.impact.affected_shipments} shipments · {money(priority.impact.revenue_exposure)} revenue exposure
              </p>
              <p>
                AI recommends: <strong>{modeSummary(priority.selected_actions)}</strong>
              </p>
              <div className="metric-row"><span>Expected SLA recovery</span><strong>{priority.approval?.sla_recovery_pct ?? "—"}%</strong></div>
              <div className="metric-row"><span>Additional cost</span><strong>{money(priority.additional_cost)}</strong></div>
              <div className="metric-row"><span>Risk</span><strong>{priority.risk_level || "—"}</strong></div>
              <div className="metric-row"><span>Approval required</span><strong>{priority.approval?.required ? "Yes" : "No"}</strong></div>
              <p className="sub">{priority.approval?.reasons?.[0] || priority.explanation?.split("\n")[0]}</p>
              <div className="actions">
                <button className="btn primary" type="button" onClick={() => onOpen(priority.incident.incident_id)}>
                  Review decision
                </button>
              </div>
            </>
          ) : (
            <EmptyState
              title="No active critical incidents"
              items={["No critical disruptions", "No SLA breaches on the current snapshot", pending ? `${pending} approval(s) still pending` : "No approvals pending"]}
            />
          )}
        </Card>
        <Card title="Network health" eyebrow={`${dashboard.network_health_pct}% overall`}>
          <ul className="health-list">
            {nodes.map((node) => {
              const state = nodeState(node, incidents);
              return (
                <li key={node.node_id}>
                  <span>{node.location}</span>
                  <Badge value={state} />
                </li>
              );
            })}
          </ul>
          <p className="sub">Node color is computed from delayed/blocked share and open incidents at that location.</p>
        </Card>
      </div>
      <div className="layout-13">
        <Card title="Attention required" actions={<button className="btn ghost" type="button" onClick={() => onNavigate("incidents")}>View all</button>}>
          <ul className="attention-list">
            <li>
              <button type="button" onClick={() => onNavigate("incidents")}>
                <Badge value="CRITICAL" /> {openCritical} critical incident{openCritical === 1 ? "" : "s"}
              </button>
            </li>
            <li>
              <button type="button" onClick={() => onNavigate("shipments")}>
                <Badge value="HIGH" /> {slaLikely} shipments delayed or blocked
              </button>
            </li>
            <li>
              <button type="button" onClick={() => onNavigate("approvals")}>
                <Badge value="MEDIUM" /> {pending} decision{pending === 1 ? "" : "s"} awaiting approval
              </button>
            </li>
            {stale ? (
              <li>
                <button type="button" onClick={() => onNavigate("integrations")}>
                  <Badge value="WATCH" /> {stale.display_name} heartbeat is stale ({relative(stale.last_heartbeat)})
                </button>
              </li>
            ) : (
              <li>
                <button type="button" onClick={() => onNavigate("integrations")}>
                  <Badge value="HEALTHY" /> Connector heartbeats are current
                </button>
              </li>
            )}
          </ul>
        </Card>
        <Card title="Live event stream" eyebrow="Notifications + audit">
          <ul className="event-stream">
            {[...notifications.map((row) => ({ time: row.created_at, text: row.title, tone: row.kind, id: row.incident_id })),
              ...audit.slice(0, 8).map((row) => ({ time: row.timestamp, text: `${row.action.replaceAll("_", " ")} · ${row.incident_id || "system"}`, tone: row.status, id: row.incident_id })),
            ]
              .sort((a, b) => new Date(b.time).getTime() - new Date(a.time).getTime())
              .slice(0, 8)
              .map((row, index) => (
                <li key={`${row.time}-${index}`}>
                  <time dateTime={row.time}>{clock(row.time)}</time>
                  <button className="chip" type="button" onClick={() => row.id && onOpen(row.id)}>
                    {row.text}
                  </button>
                </li>
              ))}
          </ul>
          {!notifications.length && !audit.length && <p className="sub">No events yet. Run a simulation to generate the stream.</p>}
        </Card>
        <Card title="AI activity" eyebrow="From current snapshot">
          <div className="metric-row"><span>Shipments on file</span><strong>{activity.monitored}</strong></div>
          <div className="metric-row"><span>Incidents analyzed</span><strong>{activity.disruptions}</strong></div>
          <div className="metric-row"><span>Human approvals pending</span><strong>{activity.approvals}</strong></div>
          <div className="metric-row"><span>Executed responses</span><strong>{activity.executed}</strong></div>
          <div className="metric-row"><span>Events processed</span><strong>{dashboard.events_processed}</strong></div>
          <p className="sub">These are database counts, not a marketing ticker.</p>
        </Card>
      </div>
      <div className="grid-2">
        <Card title="Simulation impact" eyebrow="Current exposure — not claimed ROI">
          <div className="metric-row"><span>Revenue at risk</span><strong>{money(dashboard.revenue_exposure)}</strong></div>
          <div className="metric-row"><span>SLA penalty exposure</span><strong>{money(dashboard.sla_penalty_exposure)}</strong></div>
          <div className="metric-row"><span>Emergency freight on plans</span><strong>{money(dashboard.additional_logistics_cost)}</strong></div>
          <div className="metric-row"><span>Shipments delayed/blocked</span><strong>{dashboard.shipments_at_risk}</strong></div>
          <p className="sub">Avoided-penalty totals are omitted until a before/after ledger exists.</p>
        </Card>
        <Card title="Open incidents">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Incident</th>
                  <th>Severity</th>
                  <th>Location</th>
                  <th>AI status</th>
                  <th>Revenue</th>
                </tr>
              </thead>
              <tbody>
                {incidents.filter(isOpenIncident).slice(0, 6).map((row) => (
                  <tr key={row.incident_id} className="clickable" onClick={() => onOpen(row.incident_id)}>
                    <td>{row.incident_id}</td>
                    <td><Badge value={row.severity} /></td>
                    <td>{row.location || "—"}</td>
                    <td>{aiStatus(row.status)}</td>
                    <td>{money(row.revenue_exposure)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      <p className={`sub ${healthClass}`}>Network health {dashboard.network_health_pct}% · last connector pulse {connectors[0]?.last_heartbeat ? relative(connectors[0].last_heartbeat) : "n/a"}</p>
    </>
  );
}
