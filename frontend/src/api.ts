const TOKEN_KEY = "reroute.token";

export function apiBase(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
  return raw.replace(/\/$/, "");
}

function apiUrl(path: string) {
  return `${apiBase()}${path}`;
}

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
  const response = await fetch(apiUrl(path), { ...init, headers });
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
export const getReady = () => api<{ status: string }>("/ready");
export const getLlmStatus = () => api<LlmStatus>("/api/llm/status");
export const getDashboard = () => api<Dashboard>("/api/dashboard");
export const getIncidents = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; status?: string; severity?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.status) query.set("status", params.status);
  if (params?.severity) query.set("severity", params.severity);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<Incident[]>(`/api/incidents${suffix}`);
};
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
export const getNotifications = (params?: { limit?: number; offset?: number; unread_only?: boolean }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.unread_only) query.set("unread_only", String(params.unread_only));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<AppNotification[]>(`/api/notifications${suffix}`);
};
export const markNotificationRead = (id: string) =>
  api<AppNotification>(`/api/notifications/${id}/read`, { method: "POST" });
export const getOrgPolicy = () => api<OrgPolicy>("/api/org/policy");
export const patchOrgPolicy = (payload: Partial<OrgPolicy>) =>
  api<OrgPolicy>("/api/org/policy", { method: "PATCH", body: JSON.stringify(payload) });
export const getShipments = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; status?: string; origin?: string; destination?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.status) query.set("status", params.status);
  if (params?.origin) query.set("origin", params.origin);
  if (params?.destination) query.set("destination", params.destination);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<ShipmentRecord[]>(`/api/shipments${suffix}`);
};
export const getShipment = (id: string) => api<ShipmentRecord>(`/api/shipments/${id}`);
export const getOrders = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; status?: string; priority?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.status) query.set("status", params.status);
  if (params?.priority) query.set("priority", params.priority);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<OrderRecord[]>(`/api/orders${suffix}`);
};
export const getInventory = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; warehouse_id?: string; product_id?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.warehouse_id) query.set("warehouse_id", params.warehouse_id);
  if (params?.product_id) query.set("product_id", params.product_id);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<InventoryRecord[]>(`/api/inventory${suffix}`);
};
export const getRoutes = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; origin?: string; destination?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.origin) query.set("origin", params.origin);
  if (params?.destination) query.set("destination", params.destination);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<RouteRecord[]>(`/api/routes${suffix}`);
};
export const getDecisions = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; incident_id?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.incident_id) query.set("incident_id", params.incident_id);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<DecisionRecord[]>(`/api/decisions${suffix}`);
};
export const getWarehouses = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<WarehouseRecord[]>(`/api/warehouses${suffix}`);
};
export const getCustomers = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; priority?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.priority) query.set("priority", params.priority);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<CustomerRecord[]>(`/api/customers${suffix}`);
};
export const getProducts = (params?: { limit?: number; offset?: number; sort_by?: string; sort_desc?: boolean; category?: string }) => {
  const query = new URLSearchParams();
  if (params?.limit) query.set("limit", String(params.limit));
  if (params?.offset) query.set("offset", String(params.offset));
  if (params?.sort_by) query.set("sort_by", params.sort_by);
  if (params?.sort_desc !== undefined) query.set("sort_desc", String(params.sort_desc));
  if (params?.category) query.set("category", params.category);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<ProductRecord[]>(`/api/products${suffix}`);
};
export const getAudit = (params?: { incident_id?: string; actor?: string; action?: string; tool?: string }) => {
  const query = new URLSearchParams();
  if (params?.incident_id) query.set("incident_id", params.incident_id);
  if (params?.actor) query.set("actor", params.actor);
  if (params?.action) query.set("action", params.action);
  if (params?.tool) query.set("tool", params.tool);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api<AuditEvent[]>(`/api/audit${suffix}`);
};
export const getIncidentAudit = (incidentId: string) => api<AuditEvent[]>(`/api/audit/${incidentId}`);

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
  database: string;
  llm_provider: string;
  llm_configured: boolean;
  llm_model: string | null;
  seeded: boolean;
  auth_required: boolean;
};

export type LlmStatus = {
  provider: string;
  configured: boolean;
  model: string | null;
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
  network_health_pct: number;
  events_processed: number;
  executed_incidents: number;
  last_sync?: string | null;
};

export type Incident = {
  incident_id: string;
  event_id: string;
  severity: string;
  status: string;
  affected_shipment_count: number;
  affected_order_count: number;
  affected_customer_count: number;
  revenue_exposure: number;
  estimated_logistics_cost_impact: number;
  sla_at_risk: number;
  explanation: string | null;
  created_at: string;
  location?: string | null;
  event_type?: string | null;
};

export type RouteOption = {
  shipment_id: string;
  mode: string;
  route_id?: string | null;
  carrier_id?: string | null;
  carrier_name?: string | null;
  origin?: string;
  destination?: string;
  cost: number;
  additional_cost: number;
  duration_hours: number;
  capacity?: number;
  available_capacity?: number;
  risk_score: number;
  sla_compliant: boolean;
  hazmat_compliant?: boolean;
  budget_compliant?: boolean;
  capacity_available?: boolean;
  overall_feasible?: boolean;
  status: string;
  selected: boolean;
  rejection_reasons: { code: string; message: string }[];
};

export type AffectedShipment = {
  shipment_id: string;
  order_id: string;
  customer_id: string;
  customer_name: string;
  customer_priority: string;
  product_id: string;
  origin: string;
  destination: string;
  current_node: string;
  transport_mode: string;
  carrier_id: string;
  route_id: string;
  quantity: number;
  status: string;
  order_value: number;
  sla_hours: number;
  sla_at_risk: boolean;
  required_delivery_date: string;
  expected_arrival_time: string;
  estimated_extra_cost: number;
};

export type InventoryTransfer = {
  product_id: string;
  from_warehouse_id: string;
  from_warehouse_name: string;
  to_warehouse_id: string;
  to_warehouse_name: string;
  quantity: number;
  transfer_cost: number;
  duration_hours: number;
  allocatable: number;
  safety_stock: number;
};

export type InventoryPlan = {
  disrupted_warehouse_ids: string[];
  products: {
    product_id: string;
    product_name: string;
    required: number;
    allocated: number;
    unmet: number;
    transfers: InventoryTransfer[];
  }[];
  total_required: number;
  total_allocated: number;
  partial: boolean;
};

export type AuditEvent = {
  audit_id: string;
  incident_id: string | null;
  timestamp: string;
  actor: string;
  action: string;
  tool_name: string | null;
  input_summary: string | null;
  output_summary: string | null;
  decision: string | null;
  reason: string | null;
  status: string;
  trace_id: string | null;
  agent_node: string | null;
  execution_time_ms: number | null;
  error: string | null;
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
    affected_inventory: number;
    affected_routes: number;
    affected_warehouses: number;
    revenue_exposure: number;
    estimated_logistics_cost_impact: number;
    sla_at_risk: number;
    severity: string;
    severity_reasons: string[];
  };
  shipments: AffectedShipment[];
  order_ids: string[];
  customer_ids: string[];
  inventory_ids: string[];
  warehouse_ids: string[];
  route_options: RouteOption[];
  selected_actions: RouteOption[];
  inventory_plan: InventoryPlan | null;
  approval: { required: boolean; reasons: string[]; sla_recovery_pct: number } | null;
  additional_cost: number;
  risk_level: string | null;
  audit: AuditEvent[];
  explanation: string | null;
  duplicate?: boolean;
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
  actor?: string | null;
  created_at?: string;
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

export type ShipmentRecord = {
  shipment_id: string;
  order_id: string;
  origin: string;
  destination: string;
  current_node: string;
  transport_mode: string;
  carrier_id: string;
  route_id: string;
  quantity: number;
  departure_time: string;
  expected_arrival_time: string;
  status: string;
};

export type OrderRecord = {
  order_id: string;
  customer_id: string;
  product_id: string;
  quantity: number;
  order_value: number;
  priority: string;
  order_date: string;
  required_delivery_date: string;
  sla_hours: number;
  status: string;
  origin: string;
  destination: string;
};

export type InventoryRecord = {
  inventory_id: string;
  warehouse_id: string;
  product_id: string;
  available_quantity: number;
  reserved_quantity: number;
  safety_stock: number;
};

export type RouteRecord = {
  route_id: string;
  origin: string;
  destination: string;
  intermediate_nodes: string[];
  transport_mode: string;
  distance_km: number;
  duration_hours: number;
  base_cost: number;
  capacity: number;
  available_capacity: number;
  risk_score: number;
  hazmat_allowed: boolean;
};

export type DecisionRecord = {
  decision_id: string;
  incident_id: string;
  shipment_id: string | null;
  recommended_action: string;
  selected_mode: string | null;
  selected_route: string | null;
  additional_cost: number;
  expected_delay_hours: number;
  sla_compliant: boolean;
  risk_score: number;
  approval_required: boolean;
  approval_status: string;
  execution_status: string;
  reason: string;
  created_at: string;
};

export type WarehouseRecord = {
  warehouse_id: string;
  name: string;
  location: string;
  country: string;
  capacity: number;
};

export type CustomerRecord = {
  customer_id: string;
  name: string;
  priority: string;
  region: string;
  sla_tier: string;
};

export type ProductRecord = {
  product_id: string;
  name: string;
  category: string;
  unit_value: number;
  hazmat: boolean;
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
