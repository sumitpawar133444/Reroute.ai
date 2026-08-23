"""Deterministic disruption impact analysis. No LLM filtering or arithmetic."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.engines.severity import ImpactFacts, classify_severity, max_priority
from app.geo import locations_match
from app.models import Carrier, Customer, Inventory, Order, Route, Shipment, Warehouse
from app.models.enums import EventType, OrderStatus, Priority, ShipmentStatus, TransportMode


IN_FLIGHT = {ShipmentStatus.IN_TRANSIT.value, ShipmentStatus.DELAYED.value, ShipmentStatus.BLOCKED.value}
OPEN_ORDERS = {OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value, OrderStatus.IN_TRANSIT.value, OrderStatus.AT_RISK.value}

DEFAULT_AFFECTED_MODES = {
    EventType.PORT_CLOSURE.value: [TransportMode.SEA.value],
    EventType.WEATHER_ANOMALY.value: [TransportMode.AIR.value, TransportMode.ROAD.value],
    EventType.CARRIER_DELAY.value: [],
    EventType.SUPPLIER_OUTAGE.value: [],
}


@dataclass
class AffectedShipmentView:
    shipment_id: str
    order_id: str
    customer_id: str
    customer_name: str
    customer_priority: str
    product_id: str
    origin: str
    destination: str
    current_node: str
    transport_mode: str
    carrier_id: str
    route_id: str
    quantity: int
    status: str
    order_value: float
    sla_hours: int
    sla_at_risk: bool
    required_delivery_date: str
    expected_arrival_time: str
    estimated_extra_cost: float


@dataclass
class ImpactResult:
    facts: ImpactFacts
    severity: str
    severity_reasons: list[str]
    shipments: list[AffectedShipmentView] = field(default_factory=list)
    order_ids: list[str] = field(default_factory=list)
    customer_ids: list[str] = field(default_factory=list)
    inventory_ids: list[str] = field(default_factory=list)
    route_ids: list[str] = field(default_factory=list)
    warehouse_ids: list[str] = field(default_factory=list)
    estimated_revenue_exposure: float = 0.0
    estimated_logistics_cost_impact: float = 0.0
    sla_at_risk: int = 0

    def to_snapshot(self) -> dict:
        return {
            "affected_shipments": self.facts.affected_shipments,
            "affected_orders": self.facts.affected_orders,
            "affected_customers": self.facts.affected_customers,
            "affected_inventory": len(self.inventory_ids),
            "affected_routes": len(self.route_ids),
            "affected_warehouses": len(self.warehouse_ids),
            "revenue_exposure": self.facts.revenue_exposure,
            "estimated_logistics_cost_impact": self.facts.estimated_logistics_cost_impact,
            "sla_at_risk": self.facts.sla_at_risk,
            "severity": self.severity,
            "severity_reasons": self.severity_reasons,
            "shipment_ids": [row.shipment_id for row in self.shipments],
            "order_ids": self.order_ids,
            "customer_ids": self.customer_ids,
            "inventory_ids": self.inventory_ids,
            "route_ids": self.route_ids,
            "warehouse_ids": self.warehouse_ids,
            "shipments": [asdict(row) for row in self.shipments],
        }


def resolve_affected_modes(event_type: str, provided: list[str] | None) -> list[str]:
    if provided:
        return [mode.upper() for mode in provided]
    return list(DEFAULT_AFFECTED_MODES.get(event_type, []))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _shipment_nodes(shipment: Shipment, route: Route | None) -> list[str]:
    nodes = [shipment.origin, shipment.destination, shipment.current_node]
    if route and route.intermediate_nodes:
        nodes.extend(route.intermediate_nodes)
    return [node for node in nodes if node]


def _touches_location(shipment: Shipment, route: Route | None, location: str) -> bool:
    return any(locations_match(node, location) for node in _shipment_nodes(shipment, route))


def _mode_allowed(shipment: Shipment, modes: list[str]) -> bool:
    if not modes:
        return True
    return shipment.transport_mode in modes


def _resolve_carrier(session: Session, location: str) -> Carrier | None:
    carrier = session.get(Carrier, location.strip())
    if carrier:
        return carrier
    target = location.strip().lower()
    for row in session.scalars(select(Carrier)):
        if row.name.lower() == target or target in row.name.lower():
            return row
    return None


def _sla_at_risk(order: Order, shipment: Shipment, delay_hours: float) -> bool:
    required = _aware(order.required_delivery_date)
    eta = _aware(shipment.expected_arrival_time)
    if required is None or eta is None:
        return False
    delayed_eta = eta + timedelta(hours=delay_hours)
    return delayed_eta > required


def _estimate_extra_cost(session: Session, shipment: Shipment, routes_by_od: dict[tuple[str, str], list[Route]]) -> float:
    current = shipment.route
    current_cost = current.base_cost if current else 0.0
    options = routes_by_od.get((shipment.origin, shipment.destination), [])
    alternates = [route for route in options if route.route_id != shipment.route_id]
    if not alternates:
        return round(current_cost * 0.25, 2)
    product = shipment.order.product if shipment.order else None
    air_ok = not (product and product.air_forbidden)
    air = [route for route in alternates if route.transport_mode == TransportMode.AIR.value]
    if air and air_ok:
        chosen = min(air, key=lambda route: route.duration_hours)
    else:
        chosen = min(alternates, key=lambda route: route.duration_hours)
    return round(max(0.0, chosen.base_cost - current_cost), 2)


def analyze_impact(
    session: Session,
    *,
    event_type: str,
    location: str,
    expected_duration_hours: float,
    affected_modes: list[str] | None = None,
    org_id: str | None = None,
) -> ImpactResult:
    modes = resolve_affected_modes(event_type, affected_modes)
    org_filter = org_id or "ORG-001"
    shipments = list(
        session.scalars(
            select(Shipment)
            .options(
                joinedload(Shipment.route),
                joinedload(Shipment.order).joinedload(Order.customer),
                joinedload(Shipment.order).joinedload(Order.product),
                joinedload(Shipment.carrier),
            )
            .where(Shipment.org_id == org_filter)
        ).unique()
    )
    routes = list(session.scalars(select(Route).where(Route.org_id == org_filter)))
    routes_by_od: dict[tuple[str, str], list[Route]] = {}
    for route in routes:
        routes_by_od.setdefault((route.origin, route.destination), []).append(route)

    selected: list[Shipment] = []
    warehouses: list[Warehouse] = []
    inventory_rows: list[Inventory] = []

    if event_type == EventType.CARRIER_DELAY.value:
        carrier = _resolve_carrier(session, location)
        if carrier:
            selected = [row for row in shipments if row.carrier_id == carrier.carrier_id and row.status in IN_FLIGHT]
        else:
            selected = [
                row
                for row in shipments
                if row.status in IN_FLIGHT and _touches_location(row, row.route, location) and _mode_allowed(row, modes)
            ]
    elif event_type == EventType.SUPPLIER_OUTAGE.value:
        warehouses = [
            row
            for row in session.scalars(select(Warehouse).where(Warehouse.org_id == org_filter))
            if locations_match(row.location, location)
        ]
        warehouse_ids = {row.warehouse_id for row in warehouses}
        inventory_rows = [
            row
            for row in session.scalars(
                select(Inventory)
                .options(joinedload(Inventory.warehouse))
                .where(Inventory.warehouse_id.in_(warehouse_ids))
            )
            if row.warehouse and row.warehouse.org_id == org_filter
        ]
        selected = [
            row
            for row in shipments
            if row.status in IN_FLIGHT
            and locations_match(row.origin, location)
            and locations_match(row.current_node, location)
        ]
    else:
        selected = [
            row
            for row in shipments
            if row.status in IN_FLIGHT
            and _touches_location(row, row.route, location)
            and _mode_allowed(row, modes)
        ]

    views: list[AffectedShipmentView] = []
    order_map: dict[str, Order] = {}
    customer_map: dict[str, Customer] = {}
    extra_total = 0.0
    sla_count = 0

    for shipment in selected:
        order = shipment.order
        customer = order.customer if order else None
        extra = _estimate_extra_cost(session, shipment, routes_by_od)
        extra_total += extra
        at_risk = bool(order) and _sla_at_risk(order, shipment, expected_duration_hours)
        if at_risk:
            sla_count += 1
        if order:
            order_map[order.order_id] = order
        if customer:
            customer_map[customer.customer_id] = customer
        views.append(
            AffectedShipmentView(
                shipment_id=shipment.shipment_id,
                order_id=shipment.order_id,
                customer_id=customer.customer_id if customer else "",
                customer_name=customer.name if customer else "",
                customer_priority=customer.priority if customer else Priority.STANDARD.value,
                product_id=order.product_id if order else "",
                origin=shipment.origin,
                destination=shipment.destination,
                current_node=shipment.current_node,
                transport_mode=shipment.transport_mode,
                carrier_id=shipment.carrier_id,
                route_id=shipment.route_id,
                quantity=shipment.quantity,
                status=shipment.status,
                order_value=order.order_value if order else 0.0,
                sla_hours=order.sla_hours if order else 0,
                sla_at_risk=at_risk,
                required_delivery_date=(_aware(order.required_delivery_date) or _now()).isoformat() if order else "",
                expected_arrival_time=(_aware(shipment.expected_arrival_time) or _now()).isoformat(),
                estimated_extra_cost=extra,
            )
        )

    pending_orders: list[Order] = []
    if event_type == EventType.SUPPLIER_OUTAGE.value:
        pending_orders = [
            row
            for row in session.scalars(select(Order).options(joinedload(Order.customer)))
            if row.status in {OrderStatus.PENDING.value, OrderStatus.CONFIRMED.value}
            and locations_match(row.origin, location)
        ]
        for order in pending_orders:
            order_map[order.order_id] = order
            if order.customer:
                customer_map[order.customer.customer_id] = order.customer

    revenue = round(sum(order.order_value for order in order_map.values()), 2)
    extra_total = round(extra_total, 2)
    priorities = [customer.priority for customer in customer_map.values()]
    facts = ImpactFacts(
        affected_shipments=len(views),
        affected_orders=len(order_map),
        affected_customers=len(customer_map),
        revenue_exposure=revenue,
        estimated_logistics_cost_impact=extra_total,
        sla_at_risk=sla_count,
        sea_shipments_impacted=sum(1 for row in views if row.transport_mode == TransportMode.SEA.value),
        critical_customers=sum(1 for row in customer_map.values() if row.priority == Priority.CRITICAL.value),
        high_customers=sum(1 for row in customer_map.values() if row.priority == Priority.HIGH.value),
        highest_customer_priority=max_priority(priorities),
    )
    classified = classify_severity(
        facts,
        event_type=event_type,
        location=location,
        expected_duration_hours=expected_duration_hours,
    )
    affected_routes = sorted({row.route_id for row in views})
    return ImpactResult(
        facts=facts,
        severity=classified.severity.value,
        severity_reasons=classified.reasons,
        shipments=sorted(views, key=lambda row: row.shipment_id),
        order_ids=sorted(order_map),
        customer_ids=sorted(customer_map),
        inventory_ids=sorted(row.inventory_id for row in inventory_rows),
        route_ids=affected_routes,
        warehouse_ids=sorted(row.warehouse_id for row in warehouses),
        estimated_revenue_exposure=revenue,
        estimated_logistics_cost_impact=extra_total,
        sla_at_risk=sla_count,
    )


def mark_at_risk(session: Session, result: ImpactResult) -> None:
    shipment_ids = {row.shipment_id for row in result.shipments if row.sla_at_risk}
    order_ids = {row.order_id for row in result.shipments if row.sla_at_risk}
    if shipment_ids:
        for shipment in session.scalars(select(Shipment).where(Shipment.shipment_id.in_(shipment_ids))):
            if shipment.status == ShipmentStatus.IN_TRANSIT.value:
                shipment.status = ShipmentStatus.DELAYED.value
    if order_ids:
        for order in session.scalars(select(Order).where(Order.order_id.in_(order_ids))):
            if order.status in {OrderStatus.IN_TRANSIT.value, OrderStatus.CONFIRMED.value}:
                order.status = OrderStatus.AT_RISK.value
