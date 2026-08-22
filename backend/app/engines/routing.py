"""Generate Air/Sea/Rail/Road alternatives for affected shipments."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.geo import city_region, locations_match, normalize_location
from app.models import Carrier, Product, Route, Shipment
from app.models.enums import CarrierStatus, EventType, TransportMode

ALL_MODES = [
    TransportMode.AIR.value,
    TransportMode.SEA.value,
    TransportMode.RAIL.value,
    TransportMode.ROAD.value,
]


@dataclass
class RouteCandidate:
    shipment_id: str
    mode: str
    route_id: str | None
    carrier_id: str | None
    carrier_name: str | None
    origin: str
    destination: str
    cost: float
    additional_cost: float
    duration_hours: float
    capacity: int
    available_capacity: int
    risk_score: float
    sla_compliant: bool
    hazmat_compliant: bool
    budget_compliant: bool
    capacity_available: bool
    overall_feasible: bool
    uses_closed_node: bool
    is_current: bool
    rejection_reasons: list[dict] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _route_blocked(route: Route, closed: str | None, mode: str, event_type: str) -> bool:
    if not closed or route is None:
        return False
    via = any(locations_match(node, closed) for node in (route.intermediate_nodes or []))
    if event_type == EventType.PORT_CLOSURE.value and mode == TransportMode.SEA.value:
        return (
            via
            or locations_match(route.origin, closed)
            or locations_match(route.destination, closed)
        )
    if event_type == EventType.WEATHER_ANOMALY.value:
        return via or locations_match(route.origin, closed) or locations_match(route.destination, closed)
    return via


def _closed_node(event_type: str, location: str, affected_modes: list[str]) -> str | None:
    if event_type in {EventType.PORT_CLOSURE.value, EventType.WEATHER_ANOMALY.value}:
        return location
    return None


def _pick_carrier(
    carriers: list[Carrier],
    *,
    mode: str,
    origin: str,
    quantity: int,
    product: Product | None,
) -> Carrier | None:
    region = city_region(origin)
    eligible = []
    for carrier in carriers:
        if carrier.status != CarrierStatus.ACTIVE.value:
            continue
        if mode not in (carrier.supported_modes or []):
            continue
        regions = carrier.supported_regions or []
        if regions and region not in regions and "GLOBAL" not in [r.upper() for r in regions]:
            # seed uses APAC/EU/MEA/NA — allow if region listed
            if region not in regions:
                continue
        eligible.append(carrier)
    if not eligible:
        return None
    if product and product.hazmat:
        supporting = [
            carrier
            for carrier in eligible
            if carrier.hazmat_supported
            and (not product.hazmat_class or product.hazmat_class in (carrier.hazmat_classes or []))
        ]
        if supporting:
            eligible = supporting
    eligible.sort(key=lambda carrier: (carrier.base_rate, -carrier.capacity))
    return eligible[0]


def _best_route(routes: list[Route], mode: str, origin: str, destination: str) -> Route | None:
    matches = [
        route
        for route in routes
        if route.transport_mode == mode
        and locations_match(route.origin, origin)
        and locations_match(route.destination, destination)
    ]
    if not matches:
        return None
    matches.sort(key=lambda route: (route.duration_hours, route.base_cost))
    return matches[0]


def generate_route_options(
    session: Session,
    shipments: list[Shipment],
    *,
    event_type: str,
    location: str,
    affected_modes: list[str] | None = None,
    max_budget_overhead: float = 75_000,
    now: datetime | None = None,
) -> list[RouteCandidate]:
    now = now or datetime.now(timezone.utc)
    routes = list(session.scalars(select(Route)))
    carriers = list(session.scalars(select(Carrier)))
    closed = _closed_node(event_type, location, affected_modes or [])
    candidates: list[RouteCandidate] = []

    for shipment in shipments:
        order = shipment.order
        product = order.product if order else None
        required = _aware(order.required_delivery_date) if order else None
        current_cost = shipment.route.base_cost if shipment.route else 0.0
        origin = shipment.current_node or shipment.origin
        destination = shipment.destination

        for mode in ALL_MODES:
            route = _best_route(routes, mode, origin, destination)
            if route is None and not locations_match(origin, shipment.origin):
                route = _best_route(routes, mode, shipment.origin, destination)
            uses_closed = bool(closed and route and _route_blocked(route, closed, mode, event_type))
            sea_blocked = (
                event_type == EventType.PORT_CLOSURE.value
                and closed
                and mode == TransportMode.SEA.value
                and uses_closed
            )
            carrier = _pick_carrier(
                carriers,
                mode=mode,
                origin=origin if route is None else route.origin,
                quantity=shipment.quantity,
                product=product,
            )
            if route is None:
                candidates.append(
                    RouteCandidate(
                        shipment_id=shipment.shipment_id,
                        mode=mode,
                        route_id=None,
                        carrier_id=None,
                        carrier_name=None,
                        origin=origin,
                        destination=destination,
                        cost=0.0,
                        additional_cost=0.0,
                        duration_hours=0.0,
                        capacity=0,
                        available_capacity=0,
                        risk_score=1.0,
                        sla_compliant=False,
                        hazmat_compliant=True,
                        budget_compliant=True,
                        capacity_available=False,
                        overall_feasible=False,
                        uses_closed_node=bool(closed and locations_match(origin, closed)),
                        is_current=False,
                        rejection_reasons=[{"code": "NO_ROUTE", "message": f"No {mode} corridor from {origin} to {destination}"}],
                        notes="No matching route in the network",
                    )
                )
                continue

            cost = round(route.base_cost, 2)
            additional = round(max(0.0, cost - current_cost), 2)
            duration = float(route.duration_hours)
            eta = now.timestamp() + duration * 3600
            sla_ok = True
            if required is not None:
                sla_ok = eta <= required.timestamp()
            capacity_ok = shipment.quantity <= (route.available_capacity or 0)
            hazmat_ok = True
            reasons: list[dict] = []
            if product and product.air_forbidden and mode == TransportMode.AIR.value:
                hazmat_ok = False
                reasons.append({"code": "HAZMAT_AIR_FORBIDDEN", "message": f"{product.name} cannot move by air"})
            if product and product.hazmat and not route.hazmat_allowed:
                hazmat_ok = False
                reasons.append({"code": "ROUTE_HAZMAT", "message": f"Route {route.route_id} does not allow hazmat"})
            if product and product.hazmat and carrier and not carrier.hazmat_supported:
                hazmat_ok = False
                reasons.append({"code": "CARRIER_HAZMAT", "message": f"{carrier.name} does not support hazmat"})
            if product and product.hazmat and carrier and product.hazmat_class and product.hazmat_class not in (carrier.hazmat_classes or []):
                hazmat_ok = False
                reasons.append({"code": "HAZMAT_CLASS", "message": f"{carrier.name} does not accept {product.hazmat_class}"})
            if sea_blocked:
                reasons.append({"code": "CLOSED_NODE", "message": f"{closed} is closed for sea traffic"})
            if not sla_ok:
                reasons.append({"code": "SLA", "message": f"{mode} transit {duration:.0f}h misses the delivery window"})
            if not capacity_ok:
                reasons.append({"code": "CAPACITY", "message": f"Need {shipment.quantity}, route has {route.available_capacity}"})
            if additional > max_budget_overhead:
                reasons.append({"code": "BUDGET", "message": f"Additional cost ${additional:,.0f} exceeds overhead cap"})
            budget_ok = additional <= max_budget_overhead
            feasible = (
                route is not None
                and carrier is not None
                and not sea_blocked
                and hazmat_ok
                and capacity_ok
            )
            # SLA/budget do not hard-kill the candidate here; constraint engine decides.
            candidates.append(
                RouteCandidate(
                    shipment_id=shipment.shipment_id,
                    mode=mode,
                    route_id=route.route_id,
                    carrier_id=carrier.carrier_id if carrier else None,
                    carrier_name=carrier.name if carrier else None,
                    origin=route.origin,
                    destination=route.destination,
                    cost=cost,
                    additional_cost=additional,
                    duration_hours=duration,
                    capacity=route.capacity,
                    available_capacity=route.available_capacity,
                    risk_score=route.risk_score,
                    sla_compliant=sla_ok,
                    hazmat_compliant=hazmat_ok,
                    budget_compliant=budget_ok,
                    capacity_available=capacity_ok,
                    overall_feasible=feasible and sla_ok and budget_ok,
                    uses_closed_node=uses_closed or sea_blocked,
                    is_current=route.route_id == shipment.route_id,
                    rejection_reasons=reasons,
                    notes="",
                )
            )
    return candidates
