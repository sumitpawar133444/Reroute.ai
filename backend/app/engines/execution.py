"""Simulated execution — updates the local network, not real carriers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Inventory, Route, Shipment
from app.models.enums import ShipmentStatus


def execute_reroute(
    session: Session,
    *,
    shipment: Shipment,
    route_id: str,
    carrier_id: str,
    mode: str,
    duration_hours: float,
) -> Shipment:
    if shipment.status == ShipmentStatus.REROUTED.value:
        raise AppError("ALREADY_EXECUTED", f"Shipment {shipment.shipment_id} already rerouted", 409)
    route = session.get(Route, route_id)
    if route is None:
        raise AppError("INVALID_ROUTE", f"Route {route_id} not found", 400)
    if shipment.quantity > route.available_capacity:
        raise AppError("CAPACITY", f"Route {route_id} has insufficient capacity", 409)

    previous = session.get(Route, shipment.route_id)
    if previous is not None:
        previous.available_capacity = min(previous.capacity, previous.available_capacity + shipment.quantity)
    route.available_capacity = max(0, route.available_capacity - shipment.quantity)

    shipment.transport_mode = mode
    shipment.carrier_id = carrier_id
    shipment.route_id = route_id
    shipment.current_node = route.origin
    shipment.expected_arrival_time = datetime.now(timezone.utc) + timedelta(hours=duration_hours)
    shipment.status = ShipmentStatus.REROUTED.value
    session.flush()
    return shipment


def execute_inventory_transfer(
    session: Session,
    *,
    from_warehouse_id: str,
    to_warehouse_id: str,
    product_id: str,
    quantity: int,
) -> None:
    source = session.scalar(
        select(Inventory).where(
            Inventory.warehouse_id == from_warehouse_id,
            Inventory.product_id == product_id,
        )
    )
    dest = session.scalar(
        select(Inventory).where(
            Inventory.warehouse_id == to_warehouse_id,
            Inventory.product_id == product_id,
        )
    )
    if source is None or source.available_quantity < quantity:
        raise AppError("MISSING_INVENTORY", "Source warehouse cannot supply the requested quantity", 409)
    source.available_quantity -= quantity
    if dest is None:
        return
    dest.available_quantity += quantity
    dest.reserved_quantity += quantity
