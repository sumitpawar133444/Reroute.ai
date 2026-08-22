import type { Incident, NetworkNode } from "../api";
import { isOpenIncident } from "./status";

export type NodeState = "HEALTHY" | "WATCH" | "ELEVATED" | "DISRUPTED";

export function nodeState(node: NetworkNode, incidents: Incident[]): NodeState {
  const related = incidents.filter(
    (row) => isOpenIncident(row) && row.location && row.location.toLowerCase() === node.location.toLowerCase()
  );
  const critical = related.some((row) => row.severity === "CRITICAL");
  const ratio = node.shipments ? node.delayed / node.shipments : 0;
  if (critical || ratio >= 0.25) return "DISRUPTED";
  if (ratio >= 0.12 || node.delayed >= 3) return "ELEVATED";
  if (ratio > 0 || related.length > 0) return "WATCH";
  return "HEALTHY";
}

export function nodeRiskScore(node: NetworkNode, incidents: Incident[]) {
  const related = incidents.filter(
    (row) => isOpenIncident(row) && row.location && row.location.toLowerCase() === node.location.toLowerCase()
  );
  const ratio = node.shipments ? node.delayed / node.shipments : 0;
  const score = Math.min(99, Math.round(ratio * 100 + related.filter((row) => row.severity === "CRITICAL").length * 35 + related.length * 8));
  return score;
}

export const CORRIDOR_LAYOUT: { location: string; x: number; y: number }[] = [
  { location: "Shanghai", x: 8, y: 34 },
  { location: "Singapore", x: 28, y: 58 },
  { location: "Colombo", x: 40, y: 78 },
  { location: "Mumbai", x: 46, y: 28 },
  { location: "Dubai", x: 62, y: 48 },
  { location: "Rotterdam", x: 80, y: 30 },
  { location: "Frankfurt", x: 92, y: 58 },
];

export const CORRIDOR_LINKS: [string, string][] = [
  ["Shanghai", "Singapore"],
  ["Singapore", "Colombo"],
  ["Singapore", "Mumbai"],
  ["Singapore", "Dubai"],
  ["Colombo", "Dubai"],
  ["Mumbai", "Dubai"],
  ["Dubai", "Rotterdam"],
  ["Rotterdam", "Frankfurt"],
];
