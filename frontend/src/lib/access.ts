import type { View } from "../types";

export type NavItem = { id: View; label: string };
export type NavGroup = { group: string; items: NavItem[] };

export const NAV_GROUPS: NavGroup[] = [
  {
    group: "Control tower",
    items: [
      { id: "overview", label: "Overview" },
      { id: "analytics", label: "Analytics" },
      { id: "alerts", label: "Alerts" },
      { id: "incidents", label: "Incidents" },
      { id: "shipments", label: "Shipments" },
      { id: "network", label: "Network" },
      { id: "inventory", label: "Inventory" },
    ],
  },
  {
    group: "AI",
    items: [
      { id: "command", label: "AI Command Center" },
      { id: "recommendations", label: "Recommendations" },
      { id: "simulate", label: "What-If Simulation" },
    ],
  },
  {
    group: "Operations",
    items: [
      { id: "approvals", label: "Approvals" },
      { id: "execution", label: "Execution" },
      { id: "audit", label: "Audit Trail" },
    ],
  },
  {
    group: "Platform",
    items: [
      { id: "integrations", label: "Integrations" },
      { id: "policies", label: "Policies" },
      { id: "settings", label: "Settings" },
    ],
  },
];

const ALL_VIEWS: View[] = NAV_GROUPS.flatMap((group) => group.items.map((item) => item.id));

const ROLE_VIEWS: Record<string, View[]> = {
  ADMIN: ALL_VIEWS,
  COORDINATOR: ALL_VIEWS.filter((view) => view !== "policies"),
  ANALYST: ALL_VIEWS.filter((view) => view !== "policies" && view !== "integrations"),
  VIEWER: ["overview", "analytics", "alerts", "incidents", "shipments", "network", "inventory", "audit", "settings"],
};

export function viewsForRole(role: string): View[] {
  return ROLE_VIEWS[role] || ROLE_VIEWS.VIEWER;
}

export function canAccessView(role: string, view: View) {
  return viewsForRole(role).includes(view);
}

export function navForRole(role: string): NavGroup[] {
  const allowed = new Set(viewsForRole(role));
  return NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => allowed.has(item.id)),
  })).filter((group) => group.items.length > 0);
}

export function canSwitchWorkspace(role: string) {
  return role === "ADMIN" || role === "COORDINATOR";
}

export function defaultExecutive(role: string) {
  return role === "VIEWER" || role === "ADMIN";
}

export function workspaceStorageKey(userId: string) {
  return `reroute.workspace.${userId}`;
}

export function readWorkspacePreference(userId: string, role: string): boolean {
  if (!canSwitchWorkspace(role)) return defaultExecutive(role);
  const stored = window.localStorage.getItem(workspaceStorageKey(userId));
  if (stored === "executive") return true;
  if (stored === "control-tower") return false;
  return defaultExecutive(role);
}

export function writeWorkspacePreference(userId: string, executive: boolean) {
  window.localStorage.setItem(workspaceStorageKey(userId), executive ? "executive" : "control-tower");
}

export function roleSummary(role: string) {
  switch (role) {
    case "ADMIN":
      return "Full desk: policies, integrations, approvals, simulation, and both executive and control-tower views.";
    case "COORDINATOR":
      return "Operate and approve HITL plans. Control tower is the home view; executive summary is optional.";
    case "ANALYST":
      return "Analyze, simulate, and recommend. Policy and connector-admin pages are hidden. Approval actions stay with coordinators.";
    default:
      return "Read-only. Executive summary plus incidents, network, and audit. No simulation or approvals.";
  }
}
