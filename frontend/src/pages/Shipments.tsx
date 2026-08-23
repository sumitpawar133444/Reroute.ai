import { useEffect, useMemo, useState, useCallback } from "react";
import {
  getCustomers,
  getIncidents,
  getOrders,
  getShipments,
  type CustomerRecord,
  type Incident,
  type OrderRecord,
  type ShipmentRecord,
} from "../api";
import { relative } from "../lib/format";
import { Badge, Card, Drawer, EmptyState, ErrorState, Skeleton } from "../ui/primitives";

export function ShipmentsPage({ onOpenIncident }: { onOpenIncident: (id: string) => void }) {
  const [rows, setRows] = useState<ShipmentRecord[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [selected, setSelected] = useState<ShipmentRecord | null>(null);
  const [status, setStatus] = useState("ALL");
  const [origin, setOrigin] = useState("ALL");
  const [mode, setMode] = useState("ALL");
  const [search, setSearch] = useState("");

  const loadShipments = useCallback(async () => {
    try {
      const params: Record<string, string | number | boolean> = {};
      if (status !== "ALL") params.status = status;
      if (origin !== "ALL") params.origin = origin;
      if (mode !== "ALL") params.transport_mode = mode;
      const data = await getShipments(params);
      setRows(data);
    } catch (err: unknown) {
      setError((err as Error).message);
    } finally {
      setReady(true);
    }
  }, [status, origin, mode]);

  useEffect(() => {
    loadShipments();
  }, [loadShipments]);

  useEffect(() => {
    Promise.all([getOrders(), getCustomers(), getIncidents()])
      .then(([orderRows, customerRows, incidentRows]) => {
        setOrders(orderRows);
        setCustomers(customerRows);
        setIncidents(incidentRows);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const orderMap = useMemo(() => Object.fromEntries(orders.map((row) => [row.order_id, row])), [orders]);
  const customerMap = useMemo(() => Object.fromEntries(customers.map((row) => [row.customer_id, row])), [customers]);
  const origins = useMemo(() => [...new Set(rows.map((row) => row.origin))], [rows]);

  const filtered = rows.filter((row) => {
    const order = orderMap[row.order_id];
    const customer = order ? customerMap[order.customer_id] : undefined;
    const q = search.trim().toLowerCase();
    if (q && ![row.shipment_id, row.order_id, row.destination, customer?.name, row.carrier_id].join(" ").toLowerCase().includes(q)) return false;
    return true;
  });

  if (!ready) return <Skeleton rows={8} />;
  if (error) return <ErrorState title="Unable to load shipments" reason={error} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Shipments</h1>
          <p className="sub">Live catalog of Helios Brands movements on the Asia → Europe corridor.</p>
        </div>
      </div>
      <Card>
        <div className="filters">
          <input placeholder="Search shipment, order, customer" value={search} onChange={(event) => setSearch(event.target.value)} />
          <select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Status">
            <option value="ALL">All statuses</option>
            {["PLANNED", "IN_TRANSIT", "DELAYED", "BLOCKED", "REROUTED", "DELIVERED"].map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={origin} onChange={(event) => setOrigin(event.target.value)} aria-label="Origin">
            <option value="ALL">All origins</option>
            {origins.map((item) => <option key={item}>{item}</option>)}
          </select>
          <select value={mode} onChange={(event) => setMode(event.target.value)} aria-label="Mode">
            <option value="ALL">All modes</option>
            {["AIR", "SEA", "RAIL", "ROAD"].map((item) => <option key={item}>{item}</option>)}
          </select>
        </div>
        {!filtered.length ? (
          <EmptyState title="No shipments match these filters" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Shipment</th>
                  <th>Order</th>
                  <th>Customer</th>
                  <th>Origin</th>
                  <th>Destination</th>
                  <th>Mode</th>
                  <th>Carrier</th>
                  <th>ETA</th>
                  <th>SLA</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((row) => {
                  const order = orderMap[row.order_id];
                  const customer = order ? customerMap[order.customer_id] : undefined;
                  const slaRisk = order?.status === "AT_RISK" || row.status === "DELAYED" || row.status === "BLOCKED";
                  return (
                    <tr key={row.shipment_id} className="clickable" onClick={() => setSelected(row)}>
                      <td>{row.shipment_id}</td>
                      <td>{row.order_id}</td>
                      <td>{customer?.name || order?.customer_id || "—"}</td>
                      <td>{row.origin}</td>
                      <td>{row.destination}</td>
                      <td>{row.transport_mode}</td>
                      <td>{row.carrier_id}</td>
                      <td>{relative(row.expected_arrival_time)}</td>
                      <td className={slaRisk ? "fail" : "pass"}>{slaRisk ? "AT RISK" : "ON TRACK"}</td>
                      <td><Badge value={row.status} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {selected && (
        <Drawer title={selected.shipment_id} onClose={() => setSelected(null)}>
          <div className="metric-row"><span>Route</span><strong>{selected.origin} → {selected.destination}</strong></div>
          <div className="metric-row"><span>Current node</span><strong>{selected.current_node}</strong></div>
          <div className="metric-row"><span>Mode / carrier</span><strong>{selected.transport_mode} · {selected.carrier_id}</strong></div>
          <div className="metric-row"><span>Route id</span><strong>{selected.route_id}</strong></div>
          <div className="metric-row"><span>Quantity</span><strong>{selected.quantity}</strong></div>
          <div className="metric-row"><span>ETA</span><strong>{relative(selected.expected_arrival_time)}</strong></div>
          <p className="sub">
            Linked incident: {incidents.find((row) => row.explanation?.includes(selected.shipment_id))?.incident_id || "None on file for this id"}
          </p>
          {incidents[0] && (
            <button className="btn ghost" type="button" onClick={() => onOpenIncident(incidents.find((row) => row.status === "AWAITING_APPROVAL")?.incident_id || incidents[0].incident_id)}>
              Open latest incident workspace
            </button>
          )}
        </Drawer>
      )}
    </>
  );
}
