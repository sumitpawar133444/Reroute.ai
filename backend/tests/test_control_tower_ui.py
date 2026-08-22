from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.main import app
from app.seed import seed_database


def test_dashboard_health_and_audit_list(session):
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
        dash = client.get("/api/dashboard").json()
        assert "network_health_pct" in dash
        assert 0 <= dash["network_health_pct"] <= 100
        assert dash["events_processed"] >= 0
        assert dash.get("last_sync")
        incidents = client.get("/api/incidents").json()
        assert isinstance(incidents, list)
        warehouses = client.get("/api/warehouses").json()
        assert any(row["location"] == "Singapore" for row in warehouses)
        customers = client.get("/api/customers").json()
        assert customers
        created = client.post("/api/simulation/run", json={"scenario": "singapore_port_closure"})
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["incident"].get("location") == "Singapore"
        audit = client.get("/api/audit").json()
        assert any(row["incident_id"] == body["incident"]["incident_id"] for row in audit)
        after = client.get("/api/dashboard").json()
        assert after["active_incidents"] >= 1
        assert after["network_health_pct"] <= dash["network_health_pct"]
    finally:
        app.dependency_overrides.clear()
