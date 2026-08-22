"""Single-tenant identity bootstrap for the demo control tower."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import AppError
from app.models import Connector, Organization, User
from app.models.enums import ConnectorStatus, UserRole
from app.security import hash_password

DEMO_ORG_ID = "ORG-001"
DEMO_COORDINATOR_EMAIL = "coordinator@reroute.ai"

DEMO_USERS = (
    ("USR-001", "admin@reroute.ai", "Maya Chen", UserRole.ADMIN.value),
    ("USR-002", DEMO_COORDINATOR_EMAIL, "Alex Rivera", UserRole.COORDINATOR.value),
    ("USR-003", "analyst@reroute.ai", "Jordan Blake", UserRole.ANALYST.value),
    ("USR-004", "viewer@reroute.ai", "Sam Okonkwo", UserRole.VIEWER.value),
)

DEMO_CONNECTORS = (
    (
        "CON-001",
        "MAERSK",
        "Maersk Ocean + Air (sandbox)",
        ["booking", "track", "reroute"],
        "Simulated carrier booking. Swap for the live Maersk Developer API later.",
    ),
    (
        "CON-002",
        "FLEXPORT",
        "Flexport (sandbox)",
        ["track", "documents"],
        "Simulated freight-forwarder events.",
    ),
    (
        "CON-003",
        "SAP_EWM",
        "SAP EWM / WMS (sandbox)",
        ["inventory", "transfer"],
        "Simulated warehouse stock moves. Reroute sits above WMS — swap this adapter for SAP EWM/OData later.",
    ),
    (
        "CON-004",
        "AIS",
        "Vessel AIS (sandbox)",
        ["position"],
        "Simulated vessel positions for sea cargo.",
    ),
    (
        "CON-005",
        "WEATHER",
        "Weather anomalies (sandbox)",
        ["alert"],
        "Simulated severe-weather feed used by Dubai scenario.",
    ),
)


def ensure_identity(session: Session) -> Organization:
    org = session.get(Organization, DEMO_ORG_ID)
    if org is None:
        org = Organization(
            org_id=DEMO_ORG_ID,
            name="Helios Brands",
            plan="sandbox",
            approval_cost_threshold=settings.approval_cost_threshold,
            max_budget_overhead=settings.max_budget_overhead,
            allow_safety_stock_breach=settings.allow_safety_stock_breach,
        )
        session.add(org)
        session.flush()
    else:
        org.name = "Helios Brands"
    if session.scalar(select(func.count()).select_from(User)) == 0:
        password_hash = hash_password(settings.demo_password)
        session.add_all(
            [
                User(
                    user_id=user_id,
                    org_id=DEMO_ORG_ID,
                    email=email,
                    name=name,
                    role=role,
                    password_hash=password_hash,
                    is_active=True,
                )
                for user_id, email, name, role in DEMO_USERS
            ]
        )
        session.flush()
    if session.scalar(select(func.count()).select_from(Connector)) == 0:
        now = datetime.now(timezone.utc)
        session.add_all(
            [
                Connector(
                    connector_id=connector_id,
                    org_id=DEMO_ORG_ID,
                    provider=provider,
                    display_name=display_name,
                    status=ConnectorStatus.SANDBOX.value,
                    capabilities=list(capabilities),
                    notes=notes,
                    last_heartbeat=now,
                )
                for connector_id, provider, display_name, capabilities, notes in DEMO_CONNECTORS
            ]
        )
        session.flush()
    else:
        now = datetime.now(timezone.utc)
        for connector in session.scalars(select(Connector).where(Connector.last_heartbeat.is_(None))):
            connector.last_heartbeat = now
        session.flush()
    return org


def get_demo_user(session: Session) -> User:
    ensure_identity(session)
    user = session.scalar(select(User).where(User.email == DEMO_COORDINATOR_EMAIL))
    if user is None:
        user = session.scalar(select(User).order_by(User.user_id))
    if user is None:
        raise RuntimeError("Demo identity was not seeded")
    return user


def load_org_policy(session: Session, org_id: str = DEMO_ORG_ID) -> Organization:
    if org_id == DEMO_ORG_ID:
        return ensure_identity(session)
    org = session.get(Organization, org_id)
    if org is None:
        raise AppError("NOT_FOUND", "Organization missing", 404)
    return org
