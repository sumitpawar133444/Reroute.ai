const TOKEN_KEY = "reroute.token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(path, { ...init, headers });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body?.error?.message || response.statusText;
    const error = new Error(message) as Error & { status?: number; code?: string };
    error.status = response.status;
    error.code = body?.error?.code;
    throw error;
  }
  return body as T;
}

export const login = (email: string, password: string) =>
  api<LoginResponse>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
export const getMe = () => api<AuthUser>("/api/auth/me");
export const getHealth = () => api<Health>("/health");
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
export const getNetwork = () => api<NetworkSnapshot>("/api/network");
export const getConnectors = () => api<Connector[]>("/api/connectors");
export const getNotifications = () => api<AppNotification[]>("/api/notifications");
export const getOrgPolicy = () => api<OrgPolicy>("/api/org/policy");
export const patchOrgPolicy = (payload: Partial<OrgPolicy>) =>
  api<OrgPolicy>("/api/org/policy", { method: "PATCH", body: JSON.stringify(payload) });

export type AuthUser = {
  user_id: string;
  email: string;
  name: string;
  role: string;
  org_id: string;
  org_name: string;
  plan: string;
};

export type LoginResponse = {
  access_token: string;
  token_type: string;
  user: AuthUser;
};

export type Health = {
  status: string;
  env: string;
  auth_required: boolean;
};

export type Dashboard = {
  active_incidents: number;
  critical_incidents: number;
  shipments_at_risk: number;
  orders_at_risk: number;
  revenue_exposure: number;
  additional_logistics_cost: number;
  sla_penalty_exposure: number;
  pending_approvals: number;
  in_transit: number;
  delivered_last_90d: number;
  corridor: string;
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

export type NetworkNode = {
  node_id: string;
  name: string;
  kind: string;
  location: string;
  country: string;
  shipments: number;
  delayed: number;
  inventory_skus: number;
};

export type NetworkSnapshot = {
  nodes: NetworkNode[];
  routes: number;
  in_transit: number;
  delayed: number;
  connectors_sandbox: number;
};

export type Connector = {
  connector_id: string;
  provider: string;
  display_name: string;
  status: string;
  capabilities: string[];
  last_heartbeat: string | null;
  notes: string;
};

export type AppNotification = {
  notification_id: string;
  kind: string;
  title: string;
  body: string;
  incident_id: string | null;
  read: boolean;
  created_at: string;
};

export type OrgPolicy = {
  org_id: string;
  name: string;
  plan: string;
  approval_cost_threshold: number;
  max_budget_overhead: number;
  allow_safety_stock_breach: boolean;
};

export function canOperate(role: string) {
  return role === "ADMIN" || role === "COORDINATOR" || role === "ANALYST";
}

export function canApprove(role: string) {
  return role === "ADMIN" || role === "COORDINATOR";
}

export function canAdmin(role: string) {
  return role === "ADMIN";
}

export const chat = (message: string) =>
  api<ChatResponse>("/api/chat", { method: "POST", body: JSON.stringify({ message }) });

export type ChatRequest = {
  message: string;
};

export type ChatResponse = {
  answer: string;
  intent: string;
  record_ids: string[];
  read_only: boolean;
};
