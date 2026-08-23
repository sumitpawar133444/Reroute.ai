import { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { getIncidents, getNetwork, type Incident, type NetworkNode, type NetworkSnapshot } from "../api";
import { money } from "../lib/format";
import { nodeRiskScore, nodeState, type NodeState } from "../lib/health";
import { isOpenIncident } from "../lib/status";
import { Badge, Card, Drawer, ErrorState, Kpi, Skeleton } from "../ui/primitives";

// ─── Real-world coordinates for each node ───────────────────────────────────
const NODE_COORDS: Record<string, [number, number]> = {
  Shanghai:  [31.2304,  121.4737],
  Singapore: [1.3521,   103.8198],
  Colombo:   [6.9271,   79.8612],
  Mumbai:    [19.0760,  72.8777],
  Dubai:     [25.2048,  55.2708],
  Rotterdam: [51.9244,  4.4777],
  Frankfurt: [50.1109,  8.6821],
};

const LINKS: [string, string][] = [
  ["Shanghai",  "Singapore"],
  ["Singapore", "Colombo"],
  ["Singapore", "Mumbai"],
  ["Singapore", "Dubai"],
  ["Colombo",   "Dubai"],
  ["Mumbai",    "Dubai"],
  ["Dubai",     "Rotterdam"],
  ["Rotterdam", "Frankfurt"],
];

// Status colors
const STATE_COLOR: Record<NodeState, string> = {
  DISRUPTED: "#ef4444",
  ELEVATED:  "#f97316",
  WATCH:     "#eab308",
  HEALTHY:   "#22c55e",
};

const STATE_SHADOW: Record<NodeState, string> = {
  DISRUPTED: "0 0 12px 4px rgba(239,68,68,0.7)",
  ELEVATED:  "0 0 12px 4px rgba(249,115,22,0.6)",
  WATCH:     "0 0 10px 3px rgba(234,179,8,0.5)",
  HEALTHY:   "0 0 8px 3px rgba(34,197,94,0.35)",
};

function makeIcon(state: NodeState, selected: boolean): L.DivIcon {
  const color = STATE_COLOR[state];
  const shadow = STATE_SHADOW[state];
  const size = selected ? 20 : 14;
  const pulse = state === "DISRUPTED" || state === "ELEVATED";

  return L.divIcon({
    className: "",
    iconAnchor: [size, size],
    iconSize: [size * 2, size * 2],
    html: `
      <div style="
        width: ${size * 2}px;
        height: ${size * 2}px;
        position: relative;
        display: flex;
        align-items: center;
        justify-content: center;
      ">
        ${pulse ? `<div style="
          position: absolute;
          width: 100%;
          height: 100%;
          border-radius: 50%;
          background: ${color};
          opacity: 0.25;
          animation: pulse-ring 1.8s ease-out infinite;
        "></div>` : ""}
        <div style="
          width: ${size}px;
          height: ${size}px;
          border-radius: 50%;
          background: ${color};
          box-shadow: ${shadow};
          border: ${selected ? "3px solid #fff" : "2px solid rgba(255,255,255,0.6)"};
          transition: all 0.2s ease;
        "></div>
      </div>
    `,
  });
}

function makeTooltip(node: NetworkNode, state: NodeState): string {
  const color = STATE_COLOR[state];
  return `
    <div style="
      background: rgba(255,255,255,0.97);
      border: 2px solid ${color};
      border-radius: 8px;
      padding: 10px 14px;
      min-width: 160px;
      box-shadow: 0 4px 16px rgba(0,0,0,0.18);
      font-family: system-ui, sans-serif;
    ">
      <div style="font-size: 13px; font-weight: 700; color: #111; margin-bottom: 4px;">${node.location}</div>
      <div style="font-size: 11px; color: ${color}; font-weight: 700; margin-bottom: 6px;">${state}</div>
      <div style="font-size: 11px; color: #555;">
        Shipments: <span style="color:#111; font-weight:600">${node.shipments}</span><br/>
        Delayed: <span style="color:${node.delayed > 0 ? color : "#111"}; font-weight:600">${node.delayed}</span>
      </div>
    </div>
  `;
}

function NetworkMap({
  nodes,
  incidents,
  selected,
  onSelect,
}: {
  nodes: NetworkNode[];
  incidents: Incident[];
  selected: NetworkNode | null;
  onSelect: (node: NetworkNode | null) => void;
}) {
  const mapRef = useRef<HTMLDivElement>(null);
  const leafletRef = useRef<L.Map | null>(null);
  const markersRef = useRef<Record<string, L.Marker>>({});
  const polylinesRef = useRef<L.Polyline[]>([]);

  const byName = useMemo(
    () => Object.fromEntries(nodes.map((n) => [n.location, n])),
    [nodes]
  );

  // Initialize map once
  useEffect(() => {
    if (!mapRef.current || leafletRef.current) return;

    const map = L.map(mapRef.current, {
      center: [25, 80],
      zoom: 3,
      minZoom: 2,
      maxZoom: 10,
      zoomControl: true,
      attributionControl: true,
    });

    // Classic light map tiles (CartoDB Positron)
    L.tileLayer(
      "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
      {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/">CartoDB</a>',
        subdomains: "abcd",
        maxZoom: 19,
      }
    ).addTo(map);

    leafletRef.current = map;

    return () => {
      map.remove();
      leafletRef.current = null;
    };
  }, []);

  // Draw markers + polylines whenever data changes
  useEffect(() => {
    const map = leafletRef.current;
    if (!map || nodes.length === 0) return;

    // Remove old markers
    Object.values(markersRef.current).forEach((m) => m.remove());
    markersRef.current = {};
    polylinesRef.current.forEach((p) => p.remove());
    polylinesRef.current = [];

    // Draw links first (so they appear under markers)
    LINKS.forEach(([a, b]) => {
      const coordsA = NODE_COORDS[a];
      const coordsB = NODE_COORDS[b];
      if (!coordsA || !coordsB) return;

      const nodeA = byName[a];
      const nodeB = byName[b];
      const stateA = nodeA ? nodeState(nodeA, incidents) : "HEALTHY";
      const stateB = nodeB ? nodeState(nodeB, incidents) : "HEALTHY";
      const worst = ["DISRUPTED", "ELEVATED", "WATCH", "HEALTHY"] as const;
      const linkState = worst[Math.min(worst.indexOf(stateA), worst.indexOf(stateB))];
      const color = STATE_COLOR[linkState];

      // Glow/shadow line underneath
      const glowLine = L.polyline([coordsA, coordsB], {
        color,
        weight: 6,
        opacity: 0.15,
        dashArray: undefined,
      }).addTo(map);

      // Main dashed route line
      const line = L.polyline([coordsA, coordsB], {
        color,
        weight: 2,
        opacity: 0.75,
        dashArray: "8 8",
        dashOffset: "0",
      }).addTo(map);

      polylinesRef.current.push(glowLine, line);
    });

    // Draw markers
    nodes.forEach((node) => {
      const coords = NODE_COORDS[node.location];
      if (!coords) return;

      const state = nodeState(node, incidents);
      const isSelected = selected?.location === node.location;
      const icon = makeIcon(state, isSelected);

      const marker = L.marker(coords, { icon })
        .addTo(map)
        .bindTooltip(makeTooltip(node, state), {
          permanent: false,
          direction: "top",
          offset: [0, -10],
          opacity: 1,
          className: "leaflet-custom-tooltip",
        });

      marker.on("click", () => {
        onSelect(selected?.location === node.location ? null : node);
      });

      markersRef.current[node.location] = marker;
    });

    // Fit map to show all nodes
    const allCoords = nodes
      .filter((n) => NODE_COORDS[n.location])
      .map((n) => NODE_COORDS[n.location] as [number, number]);
    if (allCoords.length > 0) {
      map.fitBounds(L.latLngBounds(allCoords).pad(0.25));
    }
  }, [nodes, incidents, byName, selected, onSelect]);

  // Update marker icons when selection changes (without full redraw)
  useEffect(() => {
    nodes.forEach((node) => {
      const marker = markersRef.current[node.location];
      if (!marker) return;
      const state = nodeState(node, incidents);
      const isSelected = selected?.location === node.location;
      marker.setIcon(makeIcon(state, isSelected));
    });
  }, [selected, nodes, incidents]);

  return <div ref={mapRef} style={{ width: "100%", height: "100%" }} />;
}

export function NetworkPage({
  onOpen,
  focusLocation,
}: {
  onOpen: (id: string) => void;
  focusLocation?: string;
}) {
  const [data, setData] = useState<NetworkSnapshot | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<NetworkNode | null>(null);

  useEffect(() => {
    Promise.all([getNetwork(), getIncidents()])
      .then(([net, rows]) => {
        setData(net);
        setIncidents(rows);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!data || !focusLocation) return;
    const node = data.nodes.find(
      (row) => row.location.toLowerCase() === focusLocation.toLowerCase()
    );
    if (node) setSelected(node);
  }, [data, focusLocation]);

  if (!data)
    return error ? (
      <ErrorState title="Unable to load network" reason={error} />
    ) : (
      <Skeleton rows={6} />
    );

  const related = (node: NetworkNode) =>
    incidents.filter(
      (row) =>
        isOpenIncident(row) &&
        (row.location || "").toLowerCase() === node.location.toLowerCase()
    );

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Network</h1>
          <p className="sub">
            Asia → Singapore → Middle East / Europe. Click any node to inspect.
          </p>
        </div>
      </div>
      <div className="kpis">
        <Kpi label="Nodes" value={data.nodes.length} />
        <Kpi label="Routes" value={data.routes} />
        <Kpi label="In transit" value={data.in_transit} />
        <Kpi label="Delayed / blocked" value={data.delayed} tone="warn" />
      </div>

      <Card title="Live corridor map">
        <div className="network-map">
          <NetworkMap
            nodes={data.nodes}
            incidents={incidents}
            selected={selected}
            onSelect={setSelected}
          />
        </div>
      </Card>

      <Card
        title="Network risk — next 24 hours"
        eyebrow="Simulation score from delayed share + open incidents"
      >
        <ul className="health-list">
          {data.nodes
            .map((node) => ({ node, score: nodeRiskScore(node, incidents) }))
            .sort((a, b) => b.score - a.score)
            .map(({ node, score }) => (
              <li
                key={node.node_id}
                style={{ cursor: "pointer" }}
                onClick={() =>
                  setSelected(
                    selected?.location === node.location ? null : node
                  )
                }
              >
                <span>{node.location}</span>
                <span>
                  {score}% <Badge value={nodeState(node, incidents)} />
                </span>
              </li>
            ))}
        </ul>
        <p className="sub">
          This is not a live weather or AIS forecast. It is a deterministic
          score on demo data.
        </p>
      </Card>

      {selected && (
        <Drawer title={selected.name} onClose={() => setSelected(null)}>
          <div className="metric-row">
            <span>Status</span>
            <Badge value={nodeState(selected, incidents)} />
          </div>
          <div className="metric-row">
            <span>Active incidents</span>
            <strong>{related(selected).length}</strong>
          </div>
          <div className="metric-row">
            <span>Shipments</span>
            <strong>{selected.shipments}</strong>
          </div>
          <div className="metric-row">
            <span>Delayed / blocked</span>
            <strong>{selected.delayed}</strong>
          </div>
          <div className="metric-row">
            <span>Revenue at risk</span>
            <strong>
              {money(
                related(selected).reduce(
                  (sum, row) => sum + row.revenue_exposure,
                  0
                )
              )}
            </strong>
          </div>
          {related(selected)[0] ? (
            <>
              <p className="sub">
                AI recommendation on {related(selected)[0].incident_id}.
              </p>
              <button
                className="btn primary"
                type="button"
                onClick={() => onOpen(related(selected)[0].incident_id)}
              >
                Review incident
              </button>
            </>
          ) : (
            <p className="sub">No open incident at this node.</p>
          )}
        </Drawer>
      )}
    </>
  );
}
