"""Load the curated demo network into the database."""

from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.data_sources import load_network_catalog
from app.db import SessionLocal, init_db
from app.models import (
    Carrier,
    Connector,
    Customer,
    Inventory,
    Order,
    Organization,
    Product,
    Route,
    Shipment,
    User,
    Warehouse,
)
from app.models.entities import DEFAULT_ORG_ID
from app.models.enums import OrderStatus, ShipmentStatus
from app.seed_history import HISTORY_DAYS, build_history

logger = logging.getLogger(__name__)

SEED_VERSION = "beachhead-v1"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_seeded(session: Session) -> bool:
    count = session.scalar(select(func.count()).select_from(Customer)) or 0
    return count > 0


def _inventory_rows(stock_matrix: dict) -> list[Inventory]:
    rows: list[Inventory] = []
    index = 1
    for warehouse_id, products in stock_matrix.items():
        for product_id, (available, reserved, safety) in products.items():
            rows.append(
                Inventory(
                    inventory_id=f"INV-{index:03d}",
                    org_id=DEFAULT_ORG_ID,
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
    product_by_id: dict,
    transit_hours: int | None = None,
) -> Order:
    product = product_by_id[product_id]
    order_date = now - timedelta(
        days=8 if status == OrderStatus.IN_TRANSIT.value else 2
    )
    required = now + timedelta(hours=sla_hours)
    return Order(
        order_id=order_id,
        org_id=DEFAULT_ORG_ID,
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
    from app.identity import ensure_identity

    if is_seeded(session) and not force:
        ensure_identity(session)
        session.commit()
        logger.info("database already seeded; skipping")
        return seed_counts(session)

    if force:
        from sqlalchemy import text

        from app.models.base import Base

        session.expunge_all()
        bind = session.get_bind()
        session.rollback()
        if bind.dialect.name == "postgresql":
            with bind.begin() as conn:
                conn.execute(text("DROP SCHEMA public CASCADE"))
                conn.execute(text("CREATE SCHEMA public"))
                conn.execute(text("GRANT ALL ON SCHEMA public TO CURRENT_USER"))
                conn.execute(text("GRANT ALL ON SCHEMA public TO public"))
        else:
            Base.metadata.drop_all(bind=bind)
        Base.metadata.create_all(bind=bind)

        # Re-stamp alembic version table since DROP SCHEMA CASCADE / drop_all removes it
        from alembic import command
        from alembic.config import Config

        cfg = Config("alembic.ini")
        command.ensure_version(cfg)
        command.stamp(cfg, "head")

    now = _now()
    ensure_identity(session)
    catalog = load_network_catalog()
    session.add_all(Customer(org_id=DEFAULT_ORG_ID, **row) for row in catalog.CUSTOMERS)
    session.add_all(Product(org_id=DEFAULT_ORG_ID, **row) for row in catalog.PRODUCTS)
    session.add_all(
        Warehouse(org_id=DEFAULT_ORG_ID, **row) for row in catalog.WAREHOUSES
    )
    session.add_all(Carrier(org_id=DEFAULT_ORG_ID, **row) for row in catalog.CARRIERS)
    session.add_all(Route(org_id=DEFAULT_ORG_ID, **row) for row in catalog.ROUTES)
    session.flush()
    session.add_all(_inventory_rows(catalog.STOCK_MATRIX))

    orders: list[Order] = []
    shipments: list[Shipment] = []
    products = catalog.PRODUCT_BY_ID

    for spec in catalog.DEMO_IN_TRANSIT:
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
                product_by_id=products,
                transit_hours=spec["eta_hours"],
            )
        )
        shipments.append(
            Shipment(
                org_id=DEFAULT_ORG_ID,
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

    for row in catalog.NETWORK_IN_TRANSIT:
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
                product_by_id=products,
                transit_hours=eta_hours,
            )
        )
        shipments.append(
            Shipment(
                org_id=DEFAULT_ORG_ID,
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

    for row in catalog.PENDING_ORDERS:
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
                product_by_id=products,
            )
        )

    history_orders, history_shipments = build_history(now=now)
    for row in (*history_orders, *history_shipments):
        row.org_id = DEFAULT_ORG_ID
    orders.extend(history_orders)
    session.add_all(orders)
    session.flush()
    session.add_all(shipments)
    session.add_all(history_shipments)
    ensure_identity(session)
    session.commit()
    counts = seed_counts(session)
    logger.info(
        "seed complete",
        extra={"status": "ok", **{f"count_{k}": v for k, v in counts.items()}},
    )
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
        "organizations": _count(Organization),
        "users": _count(User),
        "connectors": _count(Connector),
        "history_days": HISTORY_DAYS,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Reroute.ai demo database")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if settings.resolved_database_url.startswith("sqlite"):
        init_db()
    with SessionLocal() as session:
        counts = seed_database(session, force=args.reset)
    print("Seeded:", counts)


if __name__ == "__main__":
    main()
