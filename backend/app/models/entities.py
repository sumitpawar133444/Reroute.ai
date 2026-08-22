"""SQLAlchemy domain entities for the simulated supply-chain network."""

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import (
    ApprovalStatus,
    CarrierStatus,
    DisruptionStatus,
    EventType,
    ExecutionStatus,
    IncidentStatus,
    OrderStatus,
    Priority,
    Severity,
    ShipmentStatus,
    SlaTier,
    TransportMode,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEFAULT_ORG_ID = "ORG-001"


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default=Priority.STANDARD.value)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    sla_tier: Mapped[str] = mapped_column(String(16), nullable=False, default=SlaTier.SILVER.value)

    orders: Mapped[list["Order"]] = relationship(back_populates="customer")


class Product(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit_value: Mapped[float] = mapped_column(Float, nullable=False)
    hazmat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    hazmat_class: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    air_forbidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    inventory: Mapped[list["Inventory"]] = relationship(back_populates="product")
    orders: Mapped[list["Order"]] = relationship(back_populates="product")


class Warehouse(Base):
    __tablename__ = "warehouses"

    warehouse_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(128), nullable=False)
    country: Mapped[str] = mapped_column(String(64), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    inventory: Mapped[list["Inventory"]] = relationship(back_populates="warehouse")


class Inventory(Base):
    __tablename__ = "inventory"

    inventory_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    warehouse_id: Mapped[str] = mapped_column(ForeignKey("warehouses.warehouse_id"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), nullable=False)
    available_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    safety_stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    warehouse: Mapped[Warehouse] = relationship(back_populates="inventory")
    product: Mapped[Product] = relationship(back_populates="inventory")


class Carrier(Base):
    __tablename__ = "carriers"

    carrier_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    supported_modes: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    supported_regions: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    hazmat_supported: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    hazmat_classes: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_rate: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=CarrierStatus.ACTIVE.value)

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="carrier")


class Route(Base):
    __tablename__ = "routes"

    route_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    origin: Mapped[str] = mapped_column(String(128), nullable=False)
    destination: Mapped[str] = mapped_column(String(128), nullable=False)
    intermediate_nodes: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    transport_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    base_cost: Mapped[float] = mapped_column(Float, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    available_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.1)
    hazmat_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="route")


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.customer_id"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    order_value: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default=Priority.STANDARD.value)
    order_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    required_delivery_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sla_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=OrderStatus.CONFIRMED.value)
    origin: Mapped[str] = mapped_column(String(128), nullable=False)
    destination: Mapped[str] = mapped_column(String(128), nullable=False)

    customer: Mapped[Customer] = relationship(back_populates="orders")
    product: Mapped[Product] = relationship(back_populates="orders")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="order")


class Shipment(Base):
    __tablename__ = "shipments"

    shipment_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.order_id"), nullable=False)
    origin: Mapped[str] = mapped_column(String(128), nullable=False)
    destination: Mapped[str] = mapped_column(String(128), nullable=False)
    current_node: Mapped[str] = mapped_column(String(128), nullable=False)
    transport_mode: Mapped[str] = mapped_column(String(16), nullable=False, default=TransportMode.SEA.value)
    carrier_id: Mapped[str] = mapped_column(ForeignKey("carriers.carrier_id"), nullable=False)
    route_id: Mapped[str] = mapped_column(ForeignKey("routes.route_id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    departure_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_arrival_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=ShipmentStatus.IN_TRANSIT.value)

    order: Mapped[Order] = relationship(back_populates="shipments")
    carrier: Mapped[Carrier] = relationship(back_populates="shipments")
    route: Mapped[Route] = relationship(back_populates="shipments")
    decisions: Mapped[list["Decision"]] = relationship(back_populates="shipment")


class DisruptionEvent(Base):
    __tablename__ = "disruption_events"

    event_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, default=EventType.PORT_CLOSURE.value)
    location: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    expected_duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    affected_modes: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="simulator")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=DisruptionStatus.OPEN.value)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    incidents: Mapped[list["Incident"]] = relationship(back_populates="event")


class Incident(Base):
    __tablename__ = "incidents"

    incident_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    event_id: Mapped[str] = mapped_column(ForeignKey("disruption_events.event_id"), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default=Severity.MEDIUM.value)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=IncidentStatus.OPEN.value)
    affected_shipment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    affected_order_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    affected_customer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue_exposure: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    estimated_logistics_cost_impact: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sla_at_risk: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    impact_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    event: Mapped[DisruptionEvent] = relationship(back_populates="incidents")
    decisions: Mapped[list["Decision"]] = relationship(back_populates="incident")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="incident")
    audit_events: Mapped[list["AuditEvent"]] = relationship(back_populates="incident")
    inventory_transfers: Mapped[list["InventoryTransfer"]] = relationship(back_populates="incident")


class Decision(Base):
    __tablename__ = "decisions"

    decision_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.incident_id"), nullable=False)
    shipment_id: Mapped[Optional[str]] = mapped_column(ForeignKey("shipments.shipment_id"), nullable=True)
    recommended_action: Mapped[str] = mapped_column(String(128), nullable=False)
    selected_mode: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    selected_route: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    additional_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    expected_delay_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    sla_compliant: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    approval_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default=ApprovalStatus.NOT_REQUIRED.value)
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default=ExecutionStatus.PENDING.value)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    alternatives: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    incident: Mapped[Incident] = relationship(back_populates="decisions")
    shipment: Mapped[Optional[Shipment]] = relationship(back_populates="decisions")


class Approval(Base):
    __tablename__ = "approvals"

    approval_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.incident_id"), nullable=False)
    additional_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default=Severity.MEDIUM.value)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    sla_recovery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=ApprovalStatus.PENDING.value)
    actor: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    incident: Mapped[Incident] = relationship(back_populates="approvals")


class InventoryTransfer(Base):
    __tablename__ = "inventory_transfers"

    transfer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    incident_id: Mapped[str] = mapped_column(ForeignKey("incidents.incident_id"), nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), nullable=False)
    from_warehouse_id: Mapped[str] = mapped_column(ForeignKey("warehouses.warehouse_id"), nullable=False)
    to_warehouse_id: Mapped[str] = mapped_column(ForeignKey("warehouses.warehouse_id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    transfer_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    duration_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=ExecutionStatus.PENDING.value)

    incident: Mapped[Incident] = relationship(back_populates="inventory_transfers")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    audit_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.org_id"), nullable=False, default=DEFAULT_ORG_ID, index=True
    )
    incident_id: Mapped[Optional[str]] = mapped_column(ForeignKey("incidents.incident_id"), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    tool_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    input_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decision: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OK")
    trace_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    agent_node: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    execution_time_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    incident: Mapped[Optional[Incident]] = relationship(back_populates="audit_events")


class Organization(Base):
    __tablename__ = "organizations"

    org_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    plan: Mapped[str] = mapped_column(String(32), nullable=False, default="sandbox")
    approval_cost_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=50_000)
    max_budget_overhead: Mapped[float] = mapped_column(Float, nullable=False, default=75_000)
    allow_safety_stock_breach: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    users: Mapped[list["User"]] = relationship(back_populates="organization")
    connectors: Mapped[list["Connector"]] = relationship(back_populates="organization")


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.org_id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    organization: Mapped[Organization] = relationship(back_populates="users")


class Connector(Base):
    __tablename__ = "connectors"

    connector_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.org_id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SANDBOX")
    capabilities: Mapped[list[Any]] = mapped_column(JSON, nullable=False, default=list)
    last_heartbeat: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    organization: Mapped[Organization] = relationship(back_populates="connectors")


class Notification(Base):
    __tablename__ = "notifications"

    notification_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.org_id"), nullable=False, index=True)
    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    incident_id: Mapped[Optional[str]] = mapped_column(ForeignKey("incidents.incident_id"), nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
