import type { Incident, IncidentDetail, RouteOption } from "../api";

export const ACTIVE_INCIDENT = new Set([
  "OPEN",
  "PROCESSING",
  "AWAITING_APPROVAL",
  "ESCALATED",
  "APPROVED",
]);

export function aiStatus(status: string) {
  switch (status) {
    case "OPEN":
      return "Detected";
    case "PROCESSING":
      return "Analyzing";
    case "AWAITING_APPROVAL":
      return "Approval Required";
    case "ESCALATED":
      return "Escalated";
    case "APPROVED":
      return "Executing";
    case "EXECUTED":
      return "Monitoring";
    case "REJECTED":
      return "Rejected";
    case "FAILED":
      return "Failed";
    default:
      return status.replaceAll("_", " ");
  }
}

export const LIFECYCLE = [
  "DETECTED",
  "ASSESSING",
  "IMPACT IDENTIFIED",
  "OPTIONS GENERATED",
  "DECISION READY",
  "AWAITING APPROVAL",
  "APPROVED",
  "EXECUTING",
  "MONITORING",
  "RESOLVED",
] as const;

export function lifecycleIndex(detail: IncidentDetail) {
  const actions = new Set(detail.audit.map((row) => row.action));
  const status = detail.incident.status;
  if (status === "FAILED") return 3;
  if (status === "REJECTED") return 5;
  if (status === "EXECUTED") return 9;
  if (status === "APPROVED") return 7;
  if (status === "AWAITING_APPROVAL" || status === "ESCALATED") return 5;
  if (actions.has("OPTIMIZATION_COMPLETE") || actions.has("HUMAN_APPROVAL_REQUIRED")) return 4;
  if (actions.has("ROUTE_OPTIONS_GENERATED")) return 3;
  if (actions.has("IMPACT_ANALYZED") || detail.impact.affected_shipments > 0) return 2;
  if (status === "PROCESSING") return 1;
  return 0;
}

export function modeCounts(actions: RouteOption[]) {
  const counts: Record<string, number> = {};
  for (const row of actions) {
    const mode = row.mode || "UNKNOWN";
    counts[mode] = (counts[mode] || 0) + 1;
  }
  return counts;
}

export function modeSummary(actions: RouteOption[]) {
  const counts = modeCounts(actions);
  const parts = Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .map(([mode, count]) => `${count} ${mode}`);
  return parts.join(" · ") || "No feasible reroute";
}

export function confidenceFromRoutes(options: RouteOption[]) {
  const selected = options.filter((row) => row.selected);
  const sample = selected.length ? selected : options;
  if (!sample.length) {
    return { score: 0, label: "LOW", factors: ["No route options were generated."], missing: ["Route alternatives"] };
  }
  const checks = [
    { ok: sample.every((row) => Boolean(row.route_id)), label: "Route data available" },
    { ok: sample.every((row) => row.capacity_available !== false), label: "Carrier capacity confirmed" },
    { ok: sample.every((row) => row.hazmat_compliant !== false), label: "Hazmat validated" },
    { ok: sample.every((row) => typeof row.sla_compliant === "boolean"), label: "SLA calculated" },
    { ok: sample.every((row) => typeof row.cost === "number"), label: "Cost verified" },
    { ok: sample.some((row) => row.overall_feasible !== false), label: "Feasible option exists" },
  ];
  const passed = checks.filter((row) => row.ok);
  const score = Math.round((passed.length / checks.length) * 100);
  const label = score >= 85 ? "HIGH" : score >= 60 ? "MEDIUM" : "LOW";
  return {
    score,
    label,
    factors: passed.map((row) => row.label),
    missing: checks.filter((row) => !row.ok).map((row) => row.label),
  };
}

export function isOpenIncident(row: Incident) {
  return ACTIVE_INCIDENT.has(row.status);
}

export function priorityIncident(rows: Incident[]) {
  const open = rows.filter(isOpenIncident);
  return [...open].sort((a, b) => {
    const severity = Number(b.severity === "CRITICAL") - Number(a.severity === "CRITICAL");
    if (severity) return severity;
    return b.revenue_exposure - a.revenue_exposure;
  })[0] || null;
}

export function whyFactors(detail: IncidentDetail) {
  const reasons = [...detail.impact.severity_reasons];
  for (const option of detail.route_options) {
    if (!option.selected) continue;
    if (option.sla_compliant) reasons.push(`${option.mode} meets SLA for ${option.shipment_id}`);
    if (option.capacity_available) reasons.push(`Carrier capacity confirmed for ${option.mode}`);
    if (option.hazmat_compliant) reasons.push(`Hazmat requirements satisfied for ${option.shipment_id}`);
  }
  for (const reason of detail.approval?.reasons || []) reasons.push(reason);
  const unique = [...new Set(reasons)];
  return unique.slice(0, 10);
}

export function rejectedByMode(options: RouteOption[]) {
  const map = new Map<string, RouteOption>();
  for (const option of options) {
    if (option.selected) continue;
    const current = map.get(option.mode);
    if (!current || (option.rejection_reasons?.length || 0) > (current.rejection_reasons?.length || 0)) {
      map.set(option.mode, option);
    }
  }
  return [...map.values()];
}

export function planComparison(detail: IncidentDetail) {
  const byShipment = new Map<string, RouteOption[]>();
  for (const option of detail.route_options) {
    const list = byShipment.get(option.shipment_id) || [];
    list.push(option);
    byShipment.set(option.shipment_id, list);
  }
  const pick = (mode: string) => {
    let cost = 0;
    let slaHits = 0;
    let count = 0;
    let feasible = 0;
    for (const options of byShipment.values()) {
      const row = options.find((item) => item.mode === mode);
      if (!row) continue;
      count += 1;
      if (row.overall_feasible !== false && !row.rejection_reasons?.length) {
        feasible += 1;
        cost += row.additional_cost || 0;
        if (row.sla_compliant) slaHits += 1;
      }
    }
    return {
      mode,
      cost,
      sla: count ? Math.round((100 * slaHits) / count) : 0,
      feasible,
      count,
    };
  };
  const aiHits = detail.selected_actions.filter((row) => row.sla_compliant).length;
  return {
    doNothing: {
      label: "Do Nothing",
      revenue: detail.impact.revenue_exposure,
      sla: 0,
      cost: 0,
      risk: detail.incident.severity,
    },
    ai: {
      label: "AI Plan",
      revenue: detail.impact.revenue_exposure,
      sla: detail.approval?.sla_recovery_pct ?? (detail.selected_actions.length ? Math.round((100 * aiHits) / detail.selected_actions.length) : 0),
      cost: detail.additional_cost,
      risk: detail.risk_level || "—",
    },
    rail: pick("RAIL"),
    air: pick("AIR"),
  };
}
