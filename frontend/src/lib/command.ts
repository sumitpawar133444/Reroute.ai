import {
  getApprovals,
  getDashboard,
  getIncident,
  getIncidents,
  getNetwork,
  type IncidentDetail,
} from "../api";
import { money } from "./format";
import { modeSummary, priorityIncident } from "./status";

export type CommandCard = {
  kind: "HIGH_PRIORITY" | "METRIC" | "LIST" | "NAV";
  title: string;
  body: string;
  facts: { label: string; value: string }[];
  incidentId?: string;
  href?: string;
};

export type CommandAnswer = {
  query: string;
  summary: string;
  cards: CommandCard[];
};

export const COMMAND_EXAMPLES = [
  "What is the biggest risk in my network?",
  "Which shipments will miss SLA today?",
  "Why is Singapore the highest-risk node?",
  "What happens if Singapore closes for 72 hours?",
  "Which shipments should we reroute?",
  "How much revenue is currently at risk?",
  "Which decisions require approval?",
  "Open the Helios analytics report",
];

function match(query: string, ...needles: string[]) {
  const text = query.toLowerCase();
  return needles.some((item) => text.includes(item));
}

export async function askControlTower(query: string): Promise<CommandAnswer> {
  const [dashboard, incidents, approvals, network] = await Promise.all([
    getDashboard(),
    getIncidents(),
    getApprovals(),
    getNetwork(),
  ]);
  const priority = priorityIncident(incidents);
  const pending = approvals.filter((row) => row.status === "PENDING");
  let detail: IncidentDetail | null = null;
  if (priority) {
    try {
      detail = await getIncident(priority.incident_id);
    } catch {
      detail = null;
    }
  }

  if (match(query, "approval", "approve", "human")) {
    return {
      query,
      summary: pending.length
        ? `${pending.length} decision${pending.length === 1 ? "" : "s"} waiting for human approval.`
        : "No decisions currently require approval.",
      cards: pending.length
        ? pending.map((row) => ({
            kind: "HIGH_PRIORITY" as const,
            title: row.incident_id,
            body: row.recommended_action,
            facts: [
              { label: "Cost", value: money(row.additional_cost) },
              { label: "SLA recovery", value: `${row.sla_recovery_pct}%` },
              { label: "Risk", value: row.risk_level },
            ],
            incidentId: row.incident_id,
            href: "approvals",
          }))
        : [
            {
              kind: "METRIC",
              title: "Pending approvals",
              body: "The approval queue is empty.",
              facts: [{ label: "Pending", value: "0" }],
              href: "approvals",
            },
          ],
    };
  }

  if (match(query, "revenue", "exposure", "at risk")) {
    return {
      query,
      summary: `Current revenue at risk is ${money(dashboard.revenue_exposure)} across ${dashboard.shipments_at_risk} delayed or blocked shipments.`,
      cards: [
        {
          kind: "METRIC",
          title: "Revenue at risk",
          body: "From active incidents only. Demo environment.",
          facts: [
            { label: "Revenue at risk", value: money(dashboard.revenue_exposure) },
            { label: "SLA exposure", value: money(dashboard.sla_penalty_exposure) },
            { label: "Shipments at risk", value: String(dashboard.shipments_at_risk) },
          ],
        },
      ],
    };
  }

  if (match(query, "sla", "miss")) {
    return {
      query,
      summary: `${dashboard.shipments_at_risk} shipments are delayed or blocked. ${dashboard.orders_at_risk} orders are marked at risk.`,
      cards: [
        {
          kind: "METRIC",
          title: "SLA exposure today",
          body: "Counts come from shipment and order status, not a forecast.",
          facts: [
            { label: "Shipments at risk", value: String(dashboard.shipments_at_risk) },
            { label: "Orders at risk", value: String(dashboard.orders_at_risk) },
            { label: "SLA penalty exposure", value: money(dashboard.sla_penalty_exposure) },
          ],
          href: "shipments",
        },
      ],
    };
  }

  if (match(query, "analytics", "power bi", "powerbi", "helios report", "control tower report")) {
    return {
      query,
      summary: "The Helios Brands Control Tower report is published in Power BI and embedded on the Analytics page.",
      cards: [
        {
          kind: "NAV",
          title: "Helios analytics",
          body: "Executive, incident, network, shipment, inventory, and audit pages. Numbers in the report come from the published semantic model.",
          facts: [{ label: "Workspace", value: "Helios Brands Control Tower" }],
          href: "analytics",
        },
      ],
    };
  }

  if (match(query, "72", "what if", "closes", "closure", "simulate")) {
    return {
      query,
      summary: "Run the Singapore port-closure scenario from What-If Simulation. The engines will recompute impact; this answer does not invent a 72-hour forecast.",
      cards: [
        {
          kind: "NAV",
          title: "What-if simulation",
          body: "Use the Singapore Port Closure scenario. Duration is set by the scenario record unless you run a custom disruption.",
          facts: [{ label: "Scenario", value: "singapore_port_closure" }],
          href: "simulate",
        },
      ],
    };
  }

  if (match(query, "singapore", "highest-risk", "node")) {
    const node = network.nodes.find((row) => row.location.toLowerCase() === "singapore");
    const related = incidents.filter((row) => (row.location || "").toLowerCase() === "singapore" && ["OPEN", "PROCESSING", "AWAITING_APPROVAL", "APPROVED", "ESCALATED"].includes(row.status));
    return {
      query,
      summary: node
        ? `Singapore currently has ${node.delayed} delayed/blocked of ${node.shipments} local shipments and ${related.length} open incident(s).`
        : "Singapore is a corridor node. Open Network for live node counts.",
      cards: [
        {
          kind: "LIST",
          title: "Singapore",
          body: related[0]?.explanation || "Node status is computed from delayed shipments and open incidents.",
          facts: [
            { label: "Shipments", value: String(node?.shipments ?? "—") },
            { label: "Delayed / blocked", value: String(node?.delayed ?? "—") },
            { label: "Open incidents", value: String(related.length) },
            { label: "Revenue at risk", value: related.length ? money(related.reduce((sum, row) => sum + row.revenue_exposure, 0)) : "—" },
          ],
          incidentId: related[0]?.incident_id,
          href: "network",
        },
      ],
    };
  }

  if (match(query, "reroute", "recommend", "should we")) {
    return {
      query,
      summary: detail
        ? `AI recommendation: ${modeSummary(detail.selected_actions)}.`
        : "No open incident currently has a reroute recommendation.",
      cards: detail
        ? [
            {
              kind: "HIGH_PRIORITY",
              title: detail.incident.incident_id,
              body: detail.event.description,
              facts: [
                { label: "Recommended", value: modeSummary(detail.selected_actions) },
                { label: "Additional cost", value: money(detail.additional_cost) },
                { label: "Approval", value: detail.approval?.required ? "Required" : "Not required" },
              ],
              incidentId: detail.incident.incident_id,
            },
          ]
        : [],
    };
  }

  const biggest = priority;
  return {
    query,
    summary: biggest
      ? `Highest current exposure is ${biggest.incident_id} at ${money(biggest.revenue_exposure)}.`
      : "No active incidents. Network is stable on the current snapshot.",
    cards: biggest
      ? [
          {
            kind: "HIGH_PRIORITY",
            title: biggest.incident_id,
            body: biggest.event_type ? `${biggest.event_type.replaceAll("_", " ")} · ${biggest.location || ""}` : biggest.explanation || "Open incident",
            facts: [
              { label: "Revenue at risk", value: money(biggest.revenue_exposure) },
              { label: "Shipments", value: String(biggest.affected_shipment_count) },
              { label: "AI status", value: biggest.status.replaceAll("_", " ") },
              { label: "Recommended", value: detail ? modeSummary(detail.selected_actions) : "Open incident" },
            ],
            incidentId: biggest.incident_id,
          },
          {
            kind: "METRIC",
            title: "Network snapshot",
            body: dashboard.corridor,
            facts: [
              { label: "Network health", value: `${dashboard.network_health_pct}%` },
              { label: "Critical incidents", value: String(dashboard.critical_incidents) },
              { label: "Pending approvals", value: String(dashboard.pending_approvals) },
            ],
          },
        ]
      : [
          {
            kind: "METRIC",
            title: "Network snapshot",
            body: "No active critical incidents.",
            facts: [
              { label: "Network health", value: `${dashboard.network_health_pct}%` },
              { label: "In transit", value: String(dashboard.in_transit) },
            ],
          },
        ],
  };
}
