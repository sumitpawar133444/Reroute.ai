from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.engines.severity import ImpactFacts, classify_severity
from app.main import app
from app.models.enums import EventType, Severity
from app.seed import seed_database
from app.services import ingest_disruption, ingest_scenario, process_disruption


def test_severity_critical_for_critical_customers():
    result = classify_severity(
        ImpactFacts(critical_customers=1, affected_shipments=2, revenue_exposure=10000),
        event_type=EventType.CARRIER_DELAY.value,
        location="Chicago",
    )
    assert result.severity == Severity.CRITICAL


def test_severity_critical_for_major_hub_port_closure():
    result = classify_severity(
        ImpactFacts(sea_shipments_impacted=3, affected_shipments=3, revenue_exposure=20000),
        event_type=EventType.PORT_CLOSURE.value,
        location="Singapore",
    )
    assert result.severity == Severity.CRITICAL
    assert any("port closure" in reason.lower() for reason in result.reasons)


def test_severity_high_for_revenue_and_sla():
    result = classify_severity(
        ImpactFacts(revenue_exposure=60_000, sla_at_risk=5, affected_shipments=6, high_customers=1),
        event_type=EventType.WEATHER_ANOMALY.value,
        location="Dubai",
    )
    assert result.severity == Severity.HIGH


def test_severity_medium_and_low():
    medium = classify_severity(
        ImpactFacts(affected_shipments=3, sla_at_risk=1, revenue_exposure=8000),
        event_type=EventType.CARRIER_DELAY.value,
        location="Johor",
        expected_duration_hours=12,
    )
    low = classify_severity(
        ImpactFacts(affected_shipments=1, sla_at_risk=0, revenue_exposure=500),
        event_type=EventType.CARRIER_DELAY.value,
        location="Johor",
        expected_duration_hours=4,
    )
    assert medium.severity == Severity.MEDIUM
    assert low.severity == Severity.LOW


def test_singapore_port_closure_is_critical(session):
    seed_database(session)
    event, duplicate = ingest_scenario(session, "singapore_port_closure")
    assert duplicate is False
    incident = process_disruption(session, event.event_id)
    assert incident.severity == Severity.CRITICAL.value
    assert incident.affected_shipment_count >= 7
    snapshot = incident.impact_snapshot or {}
    assert snapshot["revenue_exposure"] >= 100_000
    assert snapshot["sla_at_risk"] >= 1
    demo_ids = {f"SHP-00{i}" for i in range(1, 8)}
    assert demo_ids.issubset(set(snapshot["shipment_ids"]))
    assert "CUS-001" in snapshot["customer_ids"]
    assert incident.estimated_logistics_cost_impact > 50_000
    assert incident.explanation
    assert "CRITICAL" in incident.explanation


def test_duplicate_disruption_is_idempotent(session):
    seed_database(session)
    first, _ = ingest_scenario(session, "singapore_port_closure")
    process_disruption(session, first.event_id)
    second, duplicate = ingest_scenario(session, "singapore_port_closure")
    assert duplicate is True
    assert second.event_id == first.event_id
    again = process_disruption(session, second.event_id)
    assert again.incident_id.startswith("INC-")
    from sqlalchemy import func, select
    from app.models import Incident

    count = session.scalar(select(func.count()).select_from(Incident)) or 0
    assert count == 1


def test_supplier_outage_hits_shanghai_inventory(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "supplier_outage")
    incident = process_disruption(session, event.event_id)
    snapshot = incident.impact_snapshot or {}
    assert "WH-SHA" in snapshot["warehouse_ids"]
    assert snapshot["affected_inventory"] >= 10
    assert snapshot["affected_orders"] >= 5


def test_carrier_delay_matches_one_ocean(session):
    seed_database(session)
    event, _ = ingest_disruption(
        session,
        event_type=EventType.CARRIER_DELAY.value,
        location="Ocean Network Express",
        description="ONE network delay",
        expected_duration_hours=36,
        affected_modes=["SEA"],
    )
    incident = process_disruption(session, event.event_id)
    snapshot = incident.impact_snapshot or {}
    assert incident.affected_shipment_count >= 1
    assert all(row["carrier_id"] == "CAR-010" for row in snapshot["shipments"])


def test_simulation_api_singapore(session):
    seed_database(session)

    def override_db():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        created = client.post("/api/simulation/run", json={"scenario": "singapore_port_closure"})
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["incident"]["severity"] == "CRITICAL"
        assert body["impact"]["affected_shipments"] >= 7
        assert body["impact"]["revenue_exposure"] >= 100000
        incident_id = body["incident"]["incident_id"]
        dashboard = client.get("/api/dashboard").json()
        assert dashboard["critical_incidents"] >= 1
        assert dashboard["revenue_exposure"] >= 100000
        audit = client.get(f"/api/audit/{incident_id}").json()
        actions = [row["action"] for row in audit]
        assert "INCIDENT_RECEIVED" in actions
        assert "INCIDENT_CLASSIFIED" in actions
        assert "IMPACT_ANALYZED" in actions
        missing = client.get("/api/incidents/INC-9999")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "NOT_FOUND"
        dup = client.post("/api/simulation/run", json={"scenario": "singapore_port_closure"})
        assert dup.status_code == 200
        assert dup.json()["duplicate"] is True
        assert dup.json()["incident"]["incident_id"] == incident_id
    finally:
        app.dependency_overrides.clear()
