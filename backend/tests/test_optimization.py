from app.engines.approval import requires_approval
from app.engines.inventory import allocate_inventory
from app.engines.routing import ALL_MODES, generate_route_options
from app.models.enums import EventType, Severity, TransportMode
from app.pipeline import approve_incident
from app.seed import seed_database
from app.services import ingest_scenario, process_disruption
from sqlalchemy import select

from app.models import Approval, Shipment


def test_four_modes_generated_for_singapore_shipment(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    incident = process_disruption(session, event.event_id)
    options = [
        row
        for row in (incident.impact_snapshot or {}).get("route_options", [])
        if row["shipment_id"] == "SHP-001"
    ]
    modes = {row["mode"] for row in options}
    assert modes == set(ALL_MODES)
    assert len(options) == 4
    air = next(row for row in options if row["mode"] == TransportMode.AIR.value)
    sea = next(row for row in options if row["mode"] == TransportMode.SEA.value)
    assert air["selected"] is True or air["overall_feasible"] is True
    assert sea["uses_closed_node"] is True or any(
        reason["code"] == "CLOSED_NODE" for reason in sea["rejection_reasons"]
    )
    assert sea["selected"] is False


def test_hazmat_air_rejected(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    incident = process_disruption(session, event.event_id)
    options = [
        row
        for row in (incident.impact_snapshot or {}).get("route_options", [])
        if row["shipment_id"] == "SHP-004" and row["mode"] == "AIR"
    ]
    assert options
    assert options[0]["hazmat_compliant"] is False
    assert options[0]["selected"] is False


def test_inventory_split_for_supplier_outage(session):
    seed_database(session)
    plan = allocate_inventory(session, disrupted_location="Shanghai")
    pump = next(row for row in plan.products if row.product_id == "PRD-007")
    assert pump.required == 500
    assert pump.allocated == 500
    assert pump.unmet == 0
    quantities = {item.from_warehouse_id: item.quantity for item in pump.transfers}
    assert "WH-SHA" not in quantities
    assert sum(quantities.values()) == 500
    assert quantities.get("WH-BOM", 0) <= 320
    assert quantities.get("WH-RTM", 0) <= 250


def test_approval_threshold_edge_cases():
    under = requires_approval(additional_cost=50_000, risk_level=Severity.MEDIUM.value)
    over = requires_approval(additional_cost=50_001, risk_level=Severity.MEDIUM.value)
    risk = requires_approval(additional_cost=10, risk_level=Severity.HIGH.value)
    assert under.approval_required is False
    assert over.approval_required is True
    assert risk.approval_required is True


def test_singapore_demo_requires_approval_and_executes(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    incident = process_disruption(session, event.event_id)
    snapshot = incident.impact_snapshot or {}
    assert incident.severity == "CRITICAL"
    assert snapshot["approval"]["required"] is True
    assert snapshot["additional_cost"] > 50_000
    approval = session.scalar(select(Approval).where(Approval.incident_id == incident.incident_id))
    assert approval is not None
    before = session.get(Shipment, "SHP-001")
    assert before.transport_mode == "SEA"
    approve_incident(session, approval.approval_id, actor="coordinator")
    after = session.get(Shipment, "SHP-001")
    assert after.transport_mode == "AIR"
    assert after.status == "REROUTED"
    session.refresh(incident)
    assert incident.status == "EXECUTED"
