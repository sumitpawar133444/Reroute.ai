import { useEffect, useMemo, useState } from "react";
import { getIncidents, getNetwork, type Incident, type NetworkNode, type NetworkSnapshot } from "../api";
import { money } from "../lib/format";
import { CORRIDOR_LAYOUT, CORRIDOR_LINKS, nodeRiskScore, nodeState } from "../lib/health";
import { isOpenIncident } from "../lib/status";
import { Badge, Card, Drawer, ErrorState, Kpi, Skeleton } from "../ui/primitives";

function linkStyle(from: { x: number; y: number }, to: { x: number; y: number }) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.sqrt(dx * dx + dy * dy);
  const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
  return {
    left: `${from.x}%`,
    top: `${from.y}%`,
    width: `${length}%`,
    transform: `rotate(${angle}deg)`,
  };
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
    const node = data.nodes.find((row) => row.location.toLowerCase() === focusLocation.toLowerCase());
    if (node) setSelected(node);
  }, [data, focusLocation]);

  const byLocation = useMemo(() => Object.fromEntries((data?.nodes || []).map((row) => [row.location, row])), [data]);

  if (!data) return error ? <ErrorState title="Unable to load network" reason={error} /> : <Skeleton rows={6} />;

  const related = (node: NetworkNode) =>
    incidents.filter((row) => isOpenIncident(row) && (row.location || "").toLowerCase() === node.location.toLowerCase());

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Network</h1>
          <p className="sub">Asia → Singapore → Middle East / Europe. Node state is computed from delayed/blocked shipments and open incidents.</p>
        </div>
      </div>
      <div className="kpis">
        <Kpi label="Nodes" value={data.nodes.length} />
        <Kpi label="Routes" value={data.routes} />
        <Kpi label="In transit" value={data.in_transit} />
        <Kpi label="Delayed / blocked" value={data.delayed} tone="warn" />
      </div>
      <Card title="Corridor control map">
        <div className="network-map" role="img" aria-label="Network corridor graph">
          {CORRIDOR_LINKS.map(([a, b]) => {
            const from = CORRIDOR_LAYOUT.find((row) => row.location === a);
            const to = CORRIDOR_LAYOUT.find((row) => row.location === b);
            if (!from || !to) return null;
            return <div key={`${a}-${b}`} className="network-link" style={linkStyle(from, to)} />;
          })}
          {CORRIDOR_LAYOUT.map((point) => {
            const node = byLocation[point.location] || data.nodes.find((row) => row.location === point.location);
            if (!node) return null;
            const state = nodeState(node, incidents);
            return (
              <button
                key={node.node_id}
                className={`network-node ${state}`}
                type="button"
                style={{ left: `${point.x}%`, top: `${point.y}%` }}
                onClick={() => setSelected(node)}
              >
                <strong>{node.location}</strong>
                <small>{state} · {node.delayed} delayed</small>
              </button>
            );
          })}
        </div>
      </Card>
      <Card title="Network risk — next 24 hours" eyebrow="Simulation score from delayed share + open incidents">
        <ul className="health-list">
          {data.nodes
            .map((node) => ({ node, score: nodeRiskScore(node, incidents) }))
            .sort((a, b) => b.score - a.score)
            .map(({ node, score }) => (
              <li key={node.node_id}>
                <span>{node.location}</span>
                <span>
                  {score}% <Badge value={nodeState(node, incidents)} />
                </span>
              </li>
            ))}
        </ul>
        <p className="sub">This is not a live weather or AIS forecast. It is a deterministic score on demo data.</p>
      </Card>
      {selected && (
        <Drawer title={selected.name} onClose={() => setSelected(null)}>
          <div className="metric-row"><span>Status</span><Badge value={nodeState(selected, incidents)} /></div>
          <div className="metric-row"><span>Active incidents</span><strong>{related(selected).length}</strong></div>
          <div className="metric-row"><span>Shipments</span><strong>{selected.shipments}</strong></div>
          <div className="metric-row"><span>Delayed / blocked</span><strong>{selected.delayed}</strong></div>
          <div className="metric-row"><span>Revenue at risk</span><strong>{money(related(selected).reduce((sum, row) => sum + row.revenue_exposure, 0))}</strong></div>
          {related(selected)[0] ? (
            <>
              <p className="sub">AI recommendation is on {related(selected)[0].incident_id}.</p>
              <button className="btn primary" type="button" onClick={() => onOpen(related(selected)[0].incident_id)}>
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
