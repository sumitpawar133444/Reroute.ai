"""Inventory reallocation across warehouses when a node is disrupted."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.geo import locations_match
from app.models import Inventory, Order, Route, Warehouse
from app.models.enums import OrderStatus, TransportMode


OPEN_DEMAND = {OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value, OrderStatus.AT_RISK.value}


@dataclass
class TransferRecommendation:
    product_id: str
    from_warehouse_id: str
    from_warehouse_name: str
    to_warehouse_id: str
    to_warehouse_name: str
    quantity: int
    transfer_cost: float
    duration_hours: float
    allocatable: int
    safety_stock: int


@dataclass
class ProductAllocation:
    product_id: str
    product_name: str
    required: int
    allocated: int
    unmet: int
    transfers: list[TransferRecommendation] = field(default_factory=list)


@dataclass
class InventoryPlan:
    disrupted_warehouse_ids: list[str]
    products: list[ProductAllocation]
    total_required: int
    total_allocated: int
    partial: bool

    def to_dict(self) -> dict:
        return {
            "disrupted_warehouse_ids": self.disrupted_warehouse_ids,
            "products": [
                {
                    "product_id": row.product_id,
                    "product_name": row.product_name,
                    "required": row.required,
                    "allocated": row.allocated,
                    "unmet": row.unmet,
                    "transfers": [asdict(item) for item in row.transfers],
                }
                for row in self.products
            ],
            "total_required": self.total_required,
            "total_allocated": self.total_allocated,
            "partial": self.partial,
        }


def _allocatable(row: Inventory, allow_safety_breach: bool) -> int:
    if allow_safety_breach:
        return max(0, row.available_quantity)
    return max(0, row.available_quantity - row.safety_stock)


def _transfer_metrics(session: Session, origin: str, destination: str) -> tuple[float, float]:
    routes = [
        route
        for route in session.scalars(select(Route))
        if locations_match(route.origin, origin) and locations_match(route.destination, destination)
    ]
    if not routes:
        return 72.0, 4000.0
    preferred = [route for route in routes if route.transport_mode != TransportMode.SEA.value]
    chosen = min(preferred or routes, key=lambda route: (route.duration_hours, route.base_cost))
    return float(chosen.duration_hours), float(chosen.base_cost)


def allocate_inventory(
    session: Session,
    *,
    disrupted_location: str,
    allow_safety_stock_breach: bool | None = None,
    org_id: str | None = None,
) -> InventoryPlan:
    allow = settings.allow_safety_stock_breach if allow_safety_stock_breach is None else allow_safety_stock_breach
    query = select(Warehouse)
    if org_id:
        query = query.where(Warehouse.org_id == org_id)
    warehouses = list(session.scalars(query))
    disrupted = [row for row in warehouses if locations_match(row.location, disrupted_location)]
    disrupted_ids = {row.warehouse_id for row in disrupted}
    if not disrupted:
        return InventoryPlan([], [], 0, 0, False)

    orders = list(
        session.scalars(
            select(Order)
            .options(joinedload(Order.product))
            .where(Order.status.in_(OPEN_DEMAND))
            .where(Order.org_id == (org_id or "ORG-001"))
        ).unique()
    )
    demand: dict[str, int] = {}
    names: dict[str, str] = {}
    for order in orders:
        if not locations_match(order.origin, disrupted_location):
            continue
        demand[order.product_id] = demand.get(order.product_id, 0) + order.quantity
        names[order.product_id] = order.product.name if order.product else order.product_id

    inventory = list(session.scalars(
        select(Inventory)
        .options(joinedload(Inventory.warehouse), joinedload(Inventory.product))
        .where(Inventory.warehouse_id.not_in(disrupted_ids))
    ))
    # Filter inventory by org_id via warehouse relationship
    if org_id:
        inventory = [row for row in inventory if row.warehouse and row.warehouse.org_id == org_id]

    by_product: dict[str, list[Inventory]] = {}
    for row in inventory:
        by_product.setdefault(row.product_id, []).append(row)

    products: list[ProductAllocation] = []
    for product_id, required in sorted(demand.items()):
        sources = by_product.get(product_id, [])
        ranked: list[tuple[float, float, Inventory, Warehouse]] = []
        target = disrupted[0]
        for row in sources:
            warehouse = row.warehouse
            duration, cost = _transfer_metrics(session, warehouse.location, target.location)
            ranked.append((duration, cost, row, warehouse))
        ranked.sort(key=lambda item: (item[0], item[1]))

        remaining = required
        transfers: list[TransferRecommendation] = []
        for duration, cost, row, warehouse in ranked:
            take = min(remaining, _allocatable(row, allow))
            if take <= 0:
                continue
            share = take / max(required, 1)
            transfers.append(
                TransferRecommendation(
                    product_id=product_id,
                    from_warehouse_id=warehouse.warehouse_id,
                    from_warehouse_name=warehouse.name,
                    to_warehouse_id=target.warehouse_id,
                    to_warehouse_name=target.name,
                    quantity=take,
                    transfer_cost=round(cost * share, 2),
                    duration_hours=duration,
                    allocatable=_allocatable(row, allow),
                    safety_stock=row.safety_stock,
                )
            )
            remaining -= take
            if remaining <= 0:
                break
        allocated = required - remaining
        products.append(
            ProductAllocation(
                product_id=product_id,
                product_name=names.get(product_id, product_id),
                required=required,
                allocated=allocated,
                unmet=remaining,
                transfers=transfers,
            )
        )

    total_required = sum(row.required for row in products)
    total_allocated = sum(row.allocated for row in products)
    return InventoryPlan(
        disrupted_warehouse_ids=sorted(disrupted_ids),
        products=products,
        total_required=total_required,
        total_allocated=total_allocated,
        partial=total_allocated < total_required,
    )
