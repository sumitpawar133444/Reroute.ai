"""Pydantic schemas mirroring the supply-chain domain."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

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


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerSchema(ORMModel):
    customer_id: str
    name: str
    priority: Priority
    region: str
    sla_tier: SlaTier


class ProductSchema(ORMModel):
    product_id: str
    name: str
    category: str
    unit_value: float
    hazmat: bool
    hazmat_class: Optional[str] = None
    air_forbidden: bool = False


class WarehouseSchema(ORMModel):
    warehouse_id: str
    name: str
    location: str
    country: str
    capacity: int


class InventorySchema(ORMModel):
    inventory_id: str
    warehouse_id: str
    product_id: str
    available_quantity: int
    reserved_quantity: int
    safety_stock: int


class CarrierSchema(ORMModel):
    carrier_id: str
    name: str
    supported_modes: list[TransportMode]
    supported_regions: list[str]
    hazmat_supported: bool
    hazmat_classes: list[str] = Field(default_factory=list)
    capacity: int
    base_rate: float
    status: CarrierStatus


class RouteSchema(ORMModel):
    route_id: str
    origin: str
    destination: str
    intermediate_nodes: list[str] = Field(default_factory=list)
    transport_mode: TransportMode
    distance_km: float
    duration_hours: float
    base_cost: float
    capacity: int
    available_capacity: int
    risk_score: float
    hazmat_allowed: bool


class OrderSchema(ORMModel):
    order_id: str
    customer_id: str
    product_id: str
    quantity: int
    order_value: float
    priority: Priority
    order_date: datetime
    required_delivery_date: datetime
    sla_hours: int
    status: OrderStatus
    origin: str
    destination: str


class ShipmentSchema(ORMModel):
    shipment_id: str
    order_id: str
    origin: str
    destination: str
    current_node: str
    transport_mode: TransportMode
    carrier_id: str
    route_id: str
    quantity: int
    departure_time: datetime
    expected_arrival_time: datetime
    status: ShipmentStatus


class DisruptionEventSchema(ORMModel):
    event_id: str
    event_type: EventType
    location: str
    severity: Optional[Severity] = None
    description: str
    start_time: datetime
    expected_duration_hours: float
    affected_modes: list[TransportMode] = Field(default_factory=list)
    source: str
    status: DisruptionStatus
    fingerprint: str


class IncidentSchema(ORMModel):
    incident_id: str
    event_id: str
    severity: Severity
    status: IncidentStatus
    affected_shipment_count: int
    affected_order_count: int
    affected_customer_count: int
    revenue_exposure: float
    estimated_logistics_cost_impact: float
    sla_at_risk: int
    explanation: Optional[str] = None
    created_at: datetime
    location: Optional[str] = None
    event_type: Optional[str] = None


class DecisionSchema(ORMModel):
    decision_id: str
    incident_id: str
    shipment_id: Optional[str] = None
    recommended_action: str
    selected_mode: Optional[TransportMode] = None
    selected_route: Optional[str] = None
    additional_cost: float
    expected_delay_hours: float
    sla_compliant: bool
    risk_score: float
    approval_required: bool
    approval_status: ApprovalStatus
    execution_status: ExecutionStatus
    reason: str
    alternatives: list[dict] = Field(default_factory=list)
    created_at: datetime


class ApprovalSchema(ORMModel):
    approval_id: str
    incident_id: str
    additional_cost: float
    risk_level: Severity
    recommended_action: str
    sla_recovery_pct: float
    reason: str
    status: ApprovalStatus
    actor: Optional[str] = None
    created_at: datetime
    decided_at: Optional[datetime] = None


class InventoryTransferSchema(ORMModel):
    transfer_id: str
    incident_id: str
    product_id: str
    from_warehouse_id: str
    to_warehouse_id: str
    quantity: int
    transfer_cost: float
    duration_hours: float
    status: ExecutionStatus


class AuditEventSchema(ORMModel):
    audit_id: str
    incident_id: Optional[str] = None
    timestamp: datetime
    actor: str
    action: str
    tool_name: Optional[str] = None
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    decision: Optional[str] = None
    reason: Optional[str] = None
    status: str
    trace_id: Optional[str] = None
    agent_node: Optional[str] = None
    execution_time_ms: Optional[float] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    env: str
    database: str
    llm_provider: str
    llm_configured: bool
    llm_model: Optional[str] = None
    seeded: bool
    auth_required: bool = False


class LLMStatusResponse(BaseModel):
    provider: str
    configured: bool
    model: Optional[str] = None


class LLMPingResponse(BaseModel):
    ok: bool
    provider: str
    model: Optional[str] = None
    reply: Optional[str] = None
    error: Optional[str] = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2_000)


class ChatResponse(BaseModel):
    answer: str = Field(max_length=4_000)
    intent: str
    record_ids: list[str] = Field(default_factory=list, max_length=25)
    read_only: bool = True
