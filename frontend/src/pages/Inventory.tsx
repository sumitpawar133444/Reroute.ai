import { useEffect, useMemo, useState, useCallback } from "react";
import {
  getIncidents,
  getIncident,
  getInventory,
  getProducts,
  getWarehouses,
  type Incident,
  type IncidentDetail,
  type InventoryRecord,
  type ProductRecord,
  type WarehouseRecord,
} from "../api";
import { money } from "../lib/format";
import { Card, EmptyState, ErrorState, Kpi, Skeleton } from "../ui/primitives";

export function InventoryPage() {
  const [rows, setRows] = useState<InventoryRecord[]>([]);
  const [warehouses, setWarehouses] = useState<WarehouseRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);
  const [plan, setPlan] = useState<IncidentDetail["inventory_plan"]>(null);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [warehouseFilter, setWarehouseFilter] = useState<string>("ALL");
  const [productFilter, setProductFilter] = useState<string>("ALL");

  const loadInventory = useCallback(async () => {
    try {
      const params: Record<string, string | number | boolean> = {};
      if (warehouseFilter !== "ALL") params.warehouse_id = warehouseFilter;
      if (productFilter !== "ALL") params.product_id = productFilter;
      const data = await getInventory(params);
      setRows(data);
    } catch (err: unknown) {
      setError((err as Error).message);
    } finally {
      setReady(true);
    }
  }, [warehouseFilter, productFilter]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  useEffect(() => {
    Promise.all([getWarehouses(), getProducts(), getIncidents()])
      .then(async ([wh, prd, incidents]) => {
        setWarehouses(wh);
        setProducts(prd);
        const withPlan = incidents.find((row: Incident) => row.event_type === "SUPPLIER_OUTAGE");
        if (withPlan) {
          const detail = await getIncident(withPlan.incident_id);
          setPlan(detail.inventory_plan);
        }
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const productMap = useMemo(() => Object.fromEntries(products.map((row) => [row.product_id, row])), [products]);
  const warehouseMap = useMemo(() => Object.fromEntries(warehouses.map((row) => [row.warehouse_id, row])), [warehouses]);
  const byWarehouse = useMemo(() => {
    const map = new Map<string, { available: number; reserved: number; breaches: number }>();
    for (const row of rows) {
      const current = map.get(row.warehouse_id) || { available: 0, reserved: 0, breaches: 0 };
      current.available += row.available_quantity;
      current.reserved += row.reserved_quantity;
      if (row.available_quantity < row.safety_stock) current.breaches += 1;
      map.set(row.warehouse_id, current);
    }
    return map;
  }, [rows]);

  const atRisk = rows.filter((row) => row.available_quantity < row.safety_stock);
  if (!ready) return <Skeleton rows={6} />;
  if (error) return <ErrorState title="Unable to load inventory" reason={error} />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Inventory</h1>
          <p className="sub">Warehouse positions from the catalog. Reallocation cards appear only when a supplier-outage incident produced a plan.</p>
        </div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <select
            value={warehouseFilter}
            onChange={(e) => setWarehouseFilter(e.target.value)}
            style={{ minWidth: "200px" }}
          >
            <option value="ALL">All warehouses</option>
            {warehouses.map((w) => <option key={w.warehouse_id} value={w.warehouse_id}>{w.name}</option>)}
          </select>
          <select
            value={productFilter}
            onChange={(e) => setProductFilter(e.target.value)}
            style={{ minWidth: "200px" }}
          >
            <option value="ALL">All products</option>
            {products.map((p) => <option key={p.product_id} value={p.product_id}>{p.name}</option>)}
          </select>
        </div>
      </div>
      <div className="kpis">
        <Kpi label="SKU rows" value={rows.length} />
        <Kpi label="Units available" value={rows.reduce((sum, row) => sum + row.available_quantity, 0).toLocaleString()} />
        <Kpi label="Safety-stock breaches" value={atRisk.length} tone={atRisk.length ? "warn" : "ok"} />
        <Kpi label="Warehouses" value={warehouses.length} />
      </div>
      {plan && (
        <Card eyebrow="Inventory reallocation recommendation" title="From the latest supplier-outage incident">
          {plan.products.map((product) => (
            <div key={product.product_id} className="scenario">
              <div>
                <strong>{product.product_name}</strong>
                <div className="sub">Required {product.required} · Allocated {product.allocated} · Unmet {product.unmet}</div>
                <div className="sub">{product.transfers.map((row) => `${row.quantity} from ${row.from_warehouse_name} → ${row.to_warehouse_name}`).join(" · ")}</div>
              </div>
              <div>{money(product.transfers.reduce((sum, row) => sum + row.transfer_cost, 0))}</div>
            </div>
          ))}
          <p className="sub">Transfer cost and quantities come from the inventory engine. SLA recovery is only shown on the incident that owns the plan.</p>
        </Card>
      )}
      <div className="grid-2">
        {warehouses.map((warehouse) => {
          const stats = byWarehouse.get(warehouse.warehouse_id) || { available: 0, reserved: 0, breaches: 0 };
          const fill = warehouse.capacity ? Math.min(100, Math.round(((stats.available + stats.reserved) / warehouse.capacity) * 100)) : 0;
          return (
            <Card key={warehouse.warehouse_id} title={warehouse.name} eyebrow={warehouse.location}>
              <div className={`inv-bar ${fill > 90 ? "danger" : fill > 70 ? "warn" : ""}`} aria-label={`Capacity ${fill}%`}>
                <span style={{ width: `${fill}%` }} />
              </div>
              <div className="metric-row"><span>On-hand + reserved vs capacity</span><strong>{fill}%</strong></div>
              <div className="metric-row"><span>Available</span><strong>{stats.available.toLocaleString()}</strong></div>
              <div className="metric-row"><span>Safety-stock breaches</span><strong>{stats.breaches}</strong></div>
            </Card>
          );
        })}
      </div>
      <Card title="Positions">
        {!rows.length ? (
          <EmptyState title="No inventory rows" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Warehouse</th>
                  <th>Available</th>
                  <th>Reserved</th>
                  <th>Safety stock</th>
                </tr>
              </thead>
              <tbody>
                {rows.slice(0, 80).map((row) => (
                  <tr key={row.inventory_id} className={row.available_quantity < row.safety_stock ? "selected-row" : ""}>
                    <td>{productMap[row.product_id]?.name || row.product_id}</td>
                    <td>{warehouseMap[row.warehouse_id]?.location || row.warehouse_id}</td>
                    <td>{row.available_quantity}</td>
                    <td>{row.reserved_quantity}</td>
                    <td>{row.safety_stock}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
