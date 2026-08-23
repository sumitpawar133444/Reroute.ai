from app.api.deps import get_db
from app.config import settings
from app.llm import LLMCompletion
from app.main import app
from app.models import Organization, Shipment, User
from app.security import hash_password
from app.seed import seed_database
from fastapi.testclient import TestClient
from sqlalchemy import func, select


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


def _token(client, email="coordinator@reroute.ai"):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": settings.demo_password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_chat_works_without_token_in_demo_mode(session, monkeypatch):
    monkeypatch.setattr(settings, "auth_required", False, raising=False)
    seed_database(session)
    client = _client(session)
    try:
        # In demo mode (AUTH_REQUIRED=false), chat should work without a token
        response = client.post(
            "/api/chat", json={"message": "Give me a dashboard summary"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["intent"] == "dashboard.summary"
        assert body["read_only"] is True
        assert body["answer"]
    finally:
        app.dependency_overrides.clear()


def test_chat_requires_bearer_token(session, monkeypatch):
    monkeypatch.setattr(settings, "auth_required", True, raising=False)
    seed_database(session)
    client = _client(session)
    try:
        response = client.post(
            "/api/chat", json={"message": "Give me a dashboard summary"}
        )
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_chat_returns_scoped_fallback_and_does_not_write(session):
    seed_database(session)
    client = _client(session)
    try:
        token = _token(client)
        before = session.scalar(select(func.count()).select_from(Shipment))
        response = client.post(
            "/api/chat",
            json={"message": "Give me a dashboard summary"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["intent"] == "dashboard.summary"
        assert body["read_only"] is True
        assert body["answer"]
        assert session.scalar(select(func.count()).select_from(Shipment)) == before
    finally:
        app.dependency_overrides.clear()


def test_chat_rejects_actions_without_calling_llm(session, monkeypatch):
    seed_database(session)
    client = _client(session)
    calls = []

    # Monkeypatch the agent's complete function
    import app.services.chat_agent as chat_agent_module

    original_complete = chat_agent_module.complete

    def fake_complete(*args, **kwargs):
        calls.append(args)
        return original_complete(*args, **kwargs)

    monkeypatch.setattr(chat_agent_module, "complete", fake_complete)
    try:
        token = _token(client)
        response = client.post(
            "/api/chat",
            json={"message": "Reroute shipment SHP-001"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json()["intent"] == "rejected"
        # The LLM should not be called for rejected requests
        assert calls == []
    finally:
        app.dependency_overrides.clear()


def test_chat_does_not_leak_another_organization(session):
    seed_database(session)
    org = Organization(
        org_id="ORG-002",
        name="Other Org",
        plan="sandbox",
        approval_cost_threshold=50_000,
        max_budget_overhead=75_000,
        allow_safety_stock_breach=False,
    )
    other = User(
        user_id="USR-0020",
        org_id="ORG-002",
        email="other@example.com",
        name="Other User",
        role="VIEWER",
        password_hash=hash_password(settings.demo_password),
        is_active=True,
    )
    shipment = session.scalar(select(Shipment).where(Shipment.org_id == "ORG-001"))
    assert shipment is not None
    shipment.org_id = "ORG-002"
    session.add_all([org, other])
    session.commit()

    client = _client(session)
    try:
        org_one = _token(client)
        response = client.post(
            "/api/chat",
            json={"message": "List my shipments"},
            headers={"Authorization": f"Bearer {org_one}"},
        )
        assert response.status_code == 200
        assert shipment.shipment_id not in response.json()["record_ids"]

        org_two = _token(client, "other@example.com")
        response = client.post(
            "/api/chat",
            json={"message": f"What is shipment {shipment.shipment_id}?"},
            headers={"Authorization": f"Bearer {org_two}"},
        )
        assert response.status_code == 200
        assert response.json()["record_ids"] == [shipment.shipment_id]
    finally:
        app.dependency_overrides.clear()


def test_chat_passes_only_allowlisted_facts_to_llm(session, monkeypatch):
    seed_database(session)
    client = _client(session)
    captured = {}

    import app.services.chat_agent as chat_agent_module

    def fake_complete(prompt, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return LLMCompletion(text="A safe answer", provider="test", model="test-model")

    monkeypatch.setattr(chat_agent_module, "complete", fake_complete)
    try:
        token = _token(client)
        response = client.post(
            "/api/chat",
            json={"message": "What is shipment SHP-001?"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json()["answer"] == "A safe answer"
        assert captured["kwargs"]["max_tokens"] == 1024  # Agent uses 1024
        assert "password_hash" not in captured["prompt"]
        # The agent prompt includes tool descriptions, not <facts>
        assert "Available tools" in captured["prompt"]
    finally:
        app.dependency_overrides.clear()