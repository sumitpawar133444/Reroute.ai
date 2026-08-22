import { useEffect, useState } from "react";
import { getConnectors, getHealth, getLlmStatus, getReady, type Connector, type Health, type LlmStatus } from "../api";
import { relative } from "../lib/format";
import { Badge, Card, ErrorState, Skeleton } from "../ui/primitives";

const GROUPS: { name: string; match: (row: Connector) => boolean }[] = [
  { name: "ERP", match: (row) => /sap s\/4|s4|erp/i.test(`${row.provider} ${row.display_name}`) },
  { name: "WMS", match: (row) => /ewm|wms/i.test(`${row.provider} ${row.display_name}`) },
  { name: "TMS / Logistics", match: (row) => /maersk|flexport|tms|carrier/i.test(`${row.provider} ${row.display_name}`) },
  { name: "External intelligence", match: (row) => /weather|port|ais|intel/i.test(`${row.provider} ${row.display_name} ${row.notes}`) },
];

export function IntegrationsPage() {
  const [rows, setRows] = useState<Connector[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [llm, setLlm] = useState<LlmStatus | null>(null);
  const [ready, setReady] = useState<string>("");
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([getConnectors(), getHealth(), getLlmStatus(), getReady().catch(() => ({ status: "unknown" }))])
      .then(([connectors, sys, model, ping]) => {
        setRows(connectors);
        setHealth(sys);
        setLlm(model);
        setReady(ping.status);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoaded(true));
  }, []);

  if (!loaded) return <Skeleton rows={6} />;
  if (error) return <ErrorState title="Unable to load integrations" reason={error} />;

  const grouped = GROUPS.map((group) => ({ ...group, rows: rows.filter(group.match) }));
  const rest = rows.filter((row) => !GROUPS.some((group) => group.match(row)));
  const services = [
    { name: "Database", ok: health?.status === "ok", detail: health?.database || "unknown" },
    { name: "API", ok: ready === "ready" || health?.status === "ok", detail: ready || health?.status || "unknown" },
    { name: "LLM", ok: Boolean(llm?.configured), detail: llm?.configured ? `${llm.provider} · ${llm.model}` : "Not configured — engines still run" },
    { name: "Routing", ok: true, detail: "Deterministic engine" },
    { name: "Inventory", ok: true, detail: "Deterministic engine" },
    { name: "Carrier APIs", ok: rows.some((row) => row.status === "SANDBOX" || row.status === "CONNECTED"), detail: "Sandbox adapters" },
  ];

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Integrations</h1>
          <p className="sub">This control tower orchestrates decisions above ERP/WMS/TMS. Connectors here are sandbox adapters.</p>
        </div>
        <span className="demo-chip">Demo environment</span>
      </div>
      <Card title="Data health" eyebrow="Record availability — completeness percentages are omitted">
        <div className="metric-row"><span>Shipment data</span><strong>Catalog API</strong></div>
        <div className="metric-row"><span>Inventory data</span><strong>Catalog API</strong></div>
        <div className="metric-row"><span>Route data</span><strong>Catalog API</strong></div>
        <div className="metric-row"><span>Carrier capacity</span><strong>{rows.filter((row) => row.last_heartbeat).length}/{rows.length} connectors with heartbeat</strong></div>
        {rows.some((row) => row.last_heartbeat && Date.now() - new Date(row.last_heartbeat).getTime() > 30 * 60 * 1000) && (
          <p className="sub">A connector heartbeat is more than 30 minutes old. Treat capacity as potentially stale.</p>
        )}
      </Card>
      <Card title="Live system health">
        <ul className="health-list">
          {services.map((row) => (
            <li key={row.name}>
              <span>{row.name}</span>
              <span>
                <Badge value={row.ok ? "HEALTHY" : "WATCH"} /> {row.detail}
              </span>
            </li>
          ))}
        </ul>
      </Card>
      {grouped.map((group) =>
        group.rows.length ? (
          <Card key={group.name} title={group.name}>
            {group.rows.map((row) => (
              <div className="scenario" key={row.connector_id}>
                <div>
                  <strong>{row.display_name}</strong>
                  <div className="sub">{row.notes}</div>
                  <div className="sub">{row.capabilities.join(" · ")}</div>
                </div>
                <div>
                  <Badge value={row.status} />
                  <div className="sub">Last sync {row.last_heartbeat ? relative(row.last_heartbeat) : "No pulse yet"}</div>
                  <div className="sub">Latency / error rate are not published by this adapter — omitted on purpose.</div>
                </div>
              </div>
            ))}
          </Card>
        ) : null
      )}
      {rest.length > 0 && (
        <Card title="Other adapters">
          {rest.map((row) => (
            <div className="scenario" key={row.connector_id}>
              <div>
                <strong>{row.display_name}</strong>
                <div className="sub">{row.notes}</div>
              </div>
              <Badge value={row.status} />
            </div>
          ))}
        </Card>
      )}
    </>
  );
}
