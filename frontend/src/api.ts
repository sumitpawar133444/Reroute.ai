export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body?.error?.message || response.statusText;
    throw new Error(message);
  }
  return body as T;
}

export const getDashboard = () => api<Dashboard>("/api/dashboard");
export const getIncidents = () => api<Incident[]>("/api/incidents");
export const getIncident = (id: string) => api<IncidentDetail>(`/api/incidents/${id}`);
export const getApprovals = () => api<Approval[]>("/api/approvals");
export const getScenarios = () => api<Scenario[]>("/api/simulation/scenarios");
export const runSimulation = (payload: Record<string, unknown>) =>
  api<IncidentDetail>("/api/simulation/run", { method: "POST", body: JSON.stringify(payload) });
export const approve = (id: string) =>
  api<IncidentDetail>(`/api/approvals/${id}/approve`, { method: "POST" });
export const reject = (id: string) =>
  api<IncidentDetail>(`/api/approvals/${id}/reject`, { method: "POST" });

export type Dashboard = {
  active_incidents: number;
  critical_incidents: number;
  shipments_at_risk: number;
  orders_at_risk: number;
  revenue_exposure: number;
  additional_logistics_cost: number;
  pending_approvals: number;
};

export type Incident = {
  incident_id: string;
  event_id: string;
  severity: string;
  status: string;
  affected_shipment_count: number;
  affected_order_count: number;
  revenue_exposure: number;
  estimated_logistics_cost_impact: number;
  sla_at_risk: number;
  explanation: string | null;
  created_at: string;
};

export type RouteOption = {
  shipment_id: string;
  mode: string;
  cost: number;
  additional_cost: number;
  duration_hours: number;
  sla_compliant: boolean;
  risk_score: number;
  status: string;
  selected: boolean;
  rejection_reasons: { code: string; message: string }[];
};

export type IncidentDetail = {
  incident: Incident;
  event: {
    event_id: string;
    event_type: string;
    location: string;
    description: string;
    expected_duration_hours: number;
    status: string;
  };
  impact: {
    affected_shipments: number;
    affected_orders: number;
    affected_customers: number;
    revenue_exposure: number;
    estimated_logistics_cost_impact: number;
    sla_at_risk: number;
    severity: string;
    severity_reasons: string[];
  };
  shipments: Record<string, unknown>[];
  route_options: RouteOption[];
  selected_actions: Record<string, unknown>[];
  inventory_plan: Record<string, unknown> | null;
  approval: { required: boolean; reasons: string[]; sla_recovery_pct: number } | null;
  additional_cost: number;
  risk_level: string | null;
  audit: { timestamp: string; action: string; reason: string | null; output_summary: string | null; actor: string }[];
  explanation: string | null;
};

export type Approval = {
  approval_id: string;
  incident_id: string;
  additional_cost: number;
  risk_level: string;
  recommended_action: string;
  sla_recovery_pct: number;
  reason: string;
  status: string;
};

export type Scenario = {
  scenario_id: string;
  name: string;
  event_type: string;
  location: string;
  expected_duration_hours: number;
  description: string;
};
