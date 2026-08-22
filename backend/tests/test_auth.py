from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.config import settings
from app.main import app
from app.seed import seed_database


def _client(session):
    def override_db():
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def test_login_and_me(session):
    seed_database(session)
    client = _client(session)
    try:
        denied = client.post("/api/auth/login", json={"email": "coordinator@reroute.ai", "password": "wrong"})
        assert denied.status_code == 401
        ok = client.post(
            "/api/auth/login",
            json={"email": "coordinator@reroute.ai", "password": settings.demo_password},
        )
        assert ok.status_code == 200, ok.text
        token = ok.json()["access_token"]
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "COORDINATOR"
        connectors = client.get("/api/connectors", headers={"Authorization": f"Bearer {token}"})
        assert connectors.status_code == 200
        assert len(connectors.json()) == 5
        network = client.get("/api/network", headers={"Authorization": f"Bearer {token}"})
        assert network.status_code == 200
        assert network.json()["nodes"]
    finally:
        app.dependency_overrides.clear()


def test_viewer_cannot_simulate_or_approve(session, monkeypatch):
    monkeypatch.setattr(settings, "auth_required", True)
    seed_database(session)
    client = _client(session)
    try:
        anonymous = client.get("/api/dashboard")
        assert anonymous.status_code == 401

        viewer = client.post(
            "/api/auth/login",
            json={"email": "viewer@reroute.ai", "password": settings.demo_password},
        ).json()["access_token"]
        blocked = client.post(
            "/api/simulation/run",
            json={"scenario": "singapore_port_closure"},
            headers={"Authorization": f"Bearer {viewer}"},
        )
        assert blocked.status_code == 403

        coordinator = client.post(
            "/api/auth/login",
            json={"email": "coordinator@reroute.ai", "password": settings.demo_password},
        ).json()["access_token"]
        created = client.post(
            "/api/simulation/run",
            json={"scenario": "singapore_port_closure"},
            headers={"Authorization": f"Bearer {coordinator}"},
        )
        assert created.status_code == 200, created.text
        approval_id = client.get("/api/approvals", headers={"Authorization": f"Bearer {coordinator}"}).json()[0][
            "approval_id"
        ]
        forbidden = client.post(
            f"/api/approvals/{approval_id}/approve",
            headers={"Authorization": f"Bearer {viewer}"},
        )
        assert forbidden.status_code == 403
        notes = client.get("/api/notifications", headers={"Authorization": f"Bearer {coordinator}"})
        assert notes.status_code == 200
        assert any(row["kind"] == "APPROVAL_REQUIRED" for row in notes.json())
    finally:
        app.dependency_overrides.clear()


def test_admin_can_update_org_policy(session):
    seed_database(session)
    client = _client(session)
    try:
        admin = client.post(
            "/api/auth/login",
            json={"email": "admin@reroute.ai", "password": settings.demo_password},
        ).json()["access_token"]
        viewer = client.post(
            "/api/auth/login",
            json={"email": "viewer@reroute.ai", "password": settings.demo_password},
        ).json()["access_token"]
        denied = client.patch(
            "/api/org/policy",
            json={"approval_cost_threshold": 60000},
            headers={"Authorization": f"Bearer {viewer}"},
        )
        assert denied.status_code == 403
        updated = client.patch(
            "/api/org/policy",
            json={"approval_cost_threshold": 60000, "max_budget_overhead": 80000},
            headers={"Authorization": f"Bearer {admin}"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["approval_cost_threshold"] == 60000
    finally:
        app.dependency_overrides.clear()
