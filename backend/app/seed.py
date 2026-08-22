"""Load the curated demo network into the database."""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal, init_db
from app.models import (
    Carrier,
    Customer,
    Inventory,
    Order,
    Product,
    Route,
    Shipment,
    Warehouse,
)
from app.models.enums import OrderStatus, ShipmentStatus
from app.seed_catalog import (
    CARRIERS,
    CUSTOMERS,
    DEMO_IN_TRANSIT,
    NETWORK_IN_TRANSIT,
    PENDING_ORDERS,
    PRODUCT_BY_ID,
    PRODUCTS,
    ROUTES,
    STOCK_MATRIX,
    WAREHOUSES,
)

logger = logging.getLogger(__name__)

SEED_VERSION = "phase2-v1"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_seeded(session: Session) -> bool:
    count = session.scalar(select(func.count()).select_from(Customer)) or 0
    return count > 0


def _inventory_rows() -> list[Inventory]:
    rows: list[Inventory] = []
    index = 1
    for warehouse_id, products in STOCK_MATRIX.items():
        for product_id, (available, reserved, safety) in products.items():
            rows.append(
                Inventory(
                    inventory_id=f"INV-{index:03d}",
                    warehouse_id=warehouse_id,
                    product_id=product_id,
                    available_quantity=available,
                    reserved_quantity=reserved,
                    safety_stock=safety,
                )
            )
            index += 1
    return rows


def _order(
    *,
    order_id: str,
    customer_id: str,
    product_id: str,
    quantity: int,
    priority: str,
    sla_hours: int,
    origin: str,
    destination: str,
    status: str,
    now: datetime,
    transit_hours: int | None = None,
) -> Order:
    product = PRODUCT_BY_ID[product_id]
    order_date = now - timedelta(days=8 if status == OrderStatus.IN_TRANSIT.value else 2)
    if transit_hours is not None:
        required = now + timedelta(hours=sla_hours)
    else:
        required = now + timedelta(hours=sla_hours)
    return Order(
        order_id=order_id,
        customer_id=customer_id,
        product_id=product_id,
        quantity=quantity,
        order_value=round(quantity * float(product["unit_value"]), 2),
        priority=priority,
        order_date=order_date,
        required_delivery_date=required,
        sla_hours=sla_hours,
        status=status,
        origin=origin,
        destination=destination,
    )


def seed_database(session: Session, *, force: bool = False) -> dict[str, int]:
    if is_seeded(session) and not force:
        logger.info("database already seeded; skipping")
        return seed_counts(session)

    if force:
        from app.models.base import Base

        session.expunge_all()
        bind = session.get_bind()
        Base.metadata.drop_all(bind=bind)
        Base.metadata.create_all(bind=bind)

    now = _now()
    session.add_all(Customer(**row) for row in CUSTOMERS)
    session.add_all(Product(**row) for row in PRODUCTS)
    session.add_all(Warehouse(**row) for row in WAREHOUSES)
    session.add_all(Carrier(**row) for row in CARRIERS)
    session.add_all(Route(**row) for row in ROUTES)
    session.flush()
    session.add_all(_inventory_rows())

    orders: list[Order] = []
    shipments: list[Shipment] = []

    for spec in DEMO_IN_TRANSIT:
        orders.append(
            _order(
                order_id=spec["order_id"],
                customer_id=spec["customer_id"],
                product_id=spec["product_id"],
                quantity=spec["quantity"],
                priority=spec["priority"],
                sla_hours=spec["sla_hours"],
                origin=spec["origin"],
                destination=spec["destination"],
                status=OrderStatus.IN_TRANSIT.value,
                now=now,
                transit_hours=spec["eta_hours"],
            )
        )
        shipments.append(
            Shipment(
                shipment_id=spec["shipment_id"],
                order_id=spec["order_id"],
                origin=spec["origin"],
                destination=spec["destination"],
                current_node=spec["current_node"],
                transport_mode=spec["transport_mode"],
                carrier_id=spec["carrier_id"],
                route_id=spec["route_id"],
                quantity=spec["quantity"],
                departure_time=now - timedelta(hours=48),
                expected_arrival_time=now + timedelta(hours=spec["eta_hours"]),
                status=ShipmentStatus.IN_TRANSIT.value,
            )
        )

    for row in NETWORK_IN_TRANSIT:
        (
            order_id,
            shipment_id,
            customer_id,
            product_id,
            quantity,
            priority,
            sla_hours,
            origin,
            destination,
            current_node,
            mode,
            carrier_id,
            route_id,
            eta_hours,
            _scenario,
        ) = row
        orders.append(
            _order(
                order_id=order_id,
                customer_id=customer_id,
                product_id=product_id,
                quantity=quantity,
                priority=priority,
                sla_hours=sla_hours,
                origin=origin,
                destination=destination,
                status=OrderStatus.IN_TRANSIT.value,
                now=now,
                transit_hours=eta_hours,
            )
        )
        shipments.append(
            Shipment(
                shipment_id=shipment_id,
                order_id=order_id,
                origin=origin,
                destination=destination,
                current_node=current_node,
                transport_mode=mode,
                carrier_id=carrier_id,
                route_id=route_id,
                quantity=quantity,
                departure_time=now - timedelta(hours=24),
                expected_arrival_time=now + timedelta(hours=eta_hours),
                status=ShipmentStatus.IN_TRANSIT.value,
            )
        )

    for row in PENDING_ORDERS:
        (
            order_id,
            customer_id,
            product_id,
            quantity,
            priority,
            sla_hours,
            origin,
            destination,
            _scenario,
        ) = row
        orders.append(
            _order(
                order_id=order_id,
                customer_id=customer_id,
                product_id=product_id,
                quantity=quantity,
                priority=priority,
                sla_hours=sla_hours,
                origin=origin,
                destination=destination,
                status=OrderStatus.CONFIRMED.value,
                now=now,
            )
        )

    session.add_all(orders)
    session.flush()
    session.add_all(shipments)
    session.commit()
    counts = seed_counts(session)
    logger.info("seed complete", extra={"status": "ok", **{f"count_{k}": v for k, v in counts.items()}})
    return counts


def seed_counts(session: Session) -> dict[str, int]:
    def _count(model) -> int:
        return int(session.scalar(select(func.count()).select_from(model)) or 0)

    return {
        "customers": _count(Customer),
        "products": _count(Product),
        "warehouses": _count(Warehouse),
        "inventory": _count(Inventory),
        "carriers": _count(Carrier),
        "routes": _count(Route),
        "orders": _count(Order),
        "shipments": _count(Shipment),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Reroute.ai demo database")
    parser.add_argument("--reset", action="store_true", help="Drop and recreate all tables before seeding")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    init_db()
    with SessionLocal() as session:
        counts = seed_database(session, force=args.reset)
    print("Seeded:", counts)


if __name__ == "__main__":
    main()
