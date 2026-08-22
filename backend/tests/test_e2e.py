from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.main import app
from app.seed import seed_database


def test_demo_flow_disruption_approval_execution(session):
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
        assert body["approval"]["required"] is True
        assert body["additional_cost"] > 50000
        shp1 = [row for row in body["route_options"] if row["shipment_id"] == "SHP-001"]
        assert {row["mode"] for row in shp1} == {"AIR", "SEA", "RAIL", "ROAD"}
        assert any(row["selected"] and row["mode"] == "AIR" for row in shp1)
        sea = next(row for row in shp1 if row["mode"] == "SEA")
        assert sea["selected"] is False
        incident_id = body["incident"]["incident_id"]
        pending = client.get("/api/approvals").json()
        approval = next(row for row in pending if row["incident_id"] == incident_id)
        executed = client.post(f"/api/approvals/{approval['approval_id']}/approve")
        assert executed.status_code == 200, executed.text
        shipment = client.get("/api/shipments/SHP-001").json()
        assert shipment["transport_mode"] == "AIR"
        assert shipment["status"] == "REROUTED"
        audit = client.get(f"/api/audit/{incident_id}").json()
        actions = {row["action"] for row in audit}
        assert "HUMAN_APPROVAL_REQUIRED" in actions
        assert "COORDINATOR_APPROVED" in actions
        assert "REROUTE_EXECUTED" in actions
        again = client.post("/api/simulation/run", json={"scenario": "singapore_port_closure"})
        assert again.json()["duplicate"] is True
        assert again.json()["incident"]["incident_id"] == incident_id
    finally:
        app.dependency_overrides.clear()
