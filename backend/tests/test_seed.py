from sqlalchemy import select

from app.config import get_settings
from app.models import Carrier, Customer, Inventory, Order, Product, Route, Shipment, Warehouse
from app.models.enums import Priority, TransportMode
from app.seed import is_seeded, seed_counts, seed_database
from app.seed_catalog import DEMO_IN_TRANSIT, PRODUCT_BY_ID, ROUTE_BY_ID, SINGAPORE_AIR_PREMIUM_ROUTES


def test_seed_meets_minimum_counts(session):
    counts = seed_database(session)
    assert counts["customers"] >= 10
    assert counts["products"] >= 20
    assert counts["warehouses"] >= 5
    assert counts["inventory"] >= 50
    assert counts["orders"] >= 100
    assert counts["shipments"] >= 50
    assert counts["carriers"] >= 10
    assert counts["routes"] >= 50
    assert counts["customers"] == 10
    assert counts["products"] == 20
    assert counts["warehouses"] == 7
    assert counts["inventory"] == 70
    assert counts["carriers"] == 10
    assert counts["routes"] == 56
    assert counts["orders"] == 280
    assert counts["shipments"] == 230
    assert counts["organizations"] == 1
    assert counts["users"] == 4
    assert counts["connectors"] == 5
    assert counts["history_days"] == 90


def test_seed_is_idempotent(session):
    first = seed_database(session)
    second = seed_database(session)
    assert is_seeded(session)
    assert first == second == seed_counts(session)


def test_referential_integrity(session):
    seed_database(session)
    customer_ids = {row.customer_id for row in session.scalars(select(Customer))}
    product_ids = {row.product_id for row in session.scalars(select(Product))}
    warehouse_ids = {row.warehouse_id for row in session.scalars(select(Warehouse))}
    carrier_ids = {row.carrier_id for row in session.scalars(select(Carrier))}
    route_ids = {row.route_id for row in session.scalars(select(Route))}
    order_ids = {row.order_id for row in session.scalars(select(Order))}

    for order in session.scalars(select(Order)):
        assert order.customer_id in customer_ids
        assert order.product_id in product_ids
        assert order.order_value == round(
            order.quantity * PRODUCT_BY_ID[order.product_id]["unit_value"], 2
        )

    for shipment in session.scalars(select(Shipment)):
        assert shipment.order_id in order_ids
        assert shipment.carrier_id in carrier_ids
        assert shipment.route_id in route_ids
        route = session.get(Route, shipment.route_id)
        assert route is not None
        assert route.origin == shipment.origin
        assert route.destination == shipment.destination
        assert route.transport_mode == shipment.transport_mode

    for item in session.scalars(select(Inventory)):
        assert item.warehouse_id in warehouse_ids
        assert item.product_id in product_ids
        assert item.available_quantity >= 0
        assert item.safety_stock >= 0


def test_network_covers_modes_priorities_and_hazmat(session):
    seed_database(session)
    modes = {row.transport_mode for row in session.scalars(select(Shipment))}
    assert modes == {mode.value for mode in TransportMode}

    priorities = {row.priority for row in session.scalars(select(Customer))}
    assert priorities == {item.value for item in Priority}

    hazmat_products = list(session.scalars(select(Product).where(Product.hazmat.is_(True))))
    assert len(hazmat_products) >= 4
    assert any(product.air_forbidden for product in hazmat_products)


def test_singapore_demo_path_is_seeded(session):
    seed_database(session)
    singapore_sea = list(
        session.scalars(
            select(Shipment).where(
                Shipment.current_node == "Singapore",
                Shipment.transport_mode == TransportMode.SEA.value,
                Shipment.status == "IN_TRANSIT",
            )
        )
    )
    assert len(singapore_sea) >= 7
    critical_touching = []
    for shipment in singapore_sea:
        order = session.get(Order, shipment.order_id)
        assert order is not None
        if order.priority == Priority.CRITICAL.value:
            critical_touching.append(shipment)
    assert len(critical_touching) >= 4

    premium = 0.0
    for spec in DEMO_IN_TRANSIT:
        product = PRODUCT_BY_ID[spec["product_id"]]
        if product["air_forbidden"]:
            continue
        sea_id, air_id = SINGAPORE_AIR_PREMIUM_ROUTES[(spec["origin"], spec["destination"])]
        premium += ROUTE_BY_ID[air_id]["base_cost"] - ROUTE_BY_ID[sea_id]["base_cost"]
    assert premium > 50_000


def test_supplier_outage_inventory_split(session):
    seed_database(session)
    by_warehouse = {
        row.warehouse_id: row
        for row in session.scalars(select(Inventory).where(Inventory.product_id == "PRD-007"))
    }
    assert by_warehouse["WH-SHA"].available_quantity == 800
    assert by_warehouse["WH-RTM"].available_quantity == 300
    assert by_warehouse["WH-BOM"].available_quantity == 400
    allocatable_rtm = by_warehouse["WH-RTM"].available_quantity - by_warehouse["WH-RTM"].safety_stock
    allocatable_bom = by_warehouse["WH-BOM"].available_quantity - by_warehouse["WH-BOM"].safety_stock
    assert allocatable_rtm == 250
    assert allocatable_bom == 320
    assert allocatable_rtm + allocatable_bom >= 500


def test_llm_credentials_load_from_environment():
    get_settings.cache_clear()
    loaded = get_settings()
    assert loaded.approval_cost_threshold == 50_000
    assert loaded.llm_provider.lower() in {"none", "openai", "anthropic"}
    if loaded.llm_provider.lower() == "anthropic":
        assert loaded.llm_configured is True
        assert loaded.is_usable_api_key(loaded.anthropic_api_key)
        assert "dummy" not in loaded.anthropic_api_key.lower()


def test_env_example_keeps_placeholder_keys():
    from pathlib import Path

    example = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")
    assert "sk-ant-api03-dummy-reroute-ai-replace-me" in example
    assert "LLM_PROVIDER=none" in example

