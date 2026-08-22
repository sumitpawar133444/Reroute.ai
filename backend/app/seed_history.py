"""Deterministic ~90 days of delivered history on the beachhead corridor."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.models import Order, Shipment
from app.models.enums import OrderStatus, ShipmentStatus
from app.seed_catalog import CUSTOMERS, PRODUCT_BY_ID, ROUTES

HISTORY_DAYS = 90
HISTORY_SHIPMENTS = 180


def build_history(*, now: datetime) -> tuple[list[Order], list[Shipment]]:
    rng = random.Random(20260822)
    customers = [row["customer_id"] for row in CUSTOMERS]
    usable_routes = [row for row in ROUTES if row["transport_mode"] in {"AIR", "SEA", "RAIL", "ROAD"}]
    orders: list[Order] = []
    shipments: list[Shipment] = []
    for index in range(HISTORY_SHIPMENTS):
        route = usable_routes[index % len(usable_routes)]
        product_id = f"PRD-{(index % 20) + 1:03d}"
        product = PRODUCT_BY_ID[product_id]
        quantity = 4 + (index % 40)
        customer_id = customers[index % len(customers)]
        delivered_at = now - timedelta(days=1 + (index % HISTORY_DAYS), hours=index % 20)
        departed = delivered_at - timedelta(hours=max(4, int(route["duration_hours"])))
        order_id = f"ORD-{101 + index:03d}"
        shipment_id = f"SHP-{101 + index:03d}"
        priority = "CRITICAL" if index % 7 == 0 else "HIGH" if index % 3 == 0 else "STANDARD"
        sla_hours = int(route["duration_hours"]) + 24
        orders.append(
            Order(
                order_id=order_id,
                customer_id=customer_id,
                product_id=product_id,
                quantity=quantity,
                order_value=round(quantity * float(product["unit_value"]), 2),
                priority=priority,
                order_date=departed - timedelta(days=1),
                required_delivery_date=departed + timedelta(hours=sla_hours),
                sla_hours=sla_hours,
                status=OrderStatus.DELIVERED.value,
                origin=route["origin"],
                destination=route["destination"],
            )
        )
        jitter = rng.randint(0, 6)
        shipments.append(
            Shipment(
                shipment_id=shipment_id,
                order_id=order_id,
                origin=route["origin"],
                destination=route["destination"],
                current_node=route["destination"],
                transport_mode=route["transport_mode"],
                carrier_id="CAR-001" if route["transport_mode"] == "SEA" else "CAR-004" if route["transport_mode"] == "AIR" else "CAR-006" if route["transport_mode"] == "RAIL" else "CAR-008",
                route_id=route["route_id"],
                quantity=quantity,
                departure_time=departed,
                expected_arrival_time=delivered_at + timedelta(hours=jitter),
                status=ShipmentStatus.DELIVERED.value,
            )
        )
    return orders, shipments
