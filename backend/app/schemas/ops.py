"""Request/response models for disruption processing APIs."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import EventType, Severity, TransportMode
from app.schemas import AuditEventSchema, DisruptionEventSchema, IncidentSchema


class DisruptionCreateRequest(BaseModel):
    event_type: EventType
    location: str
    expected_duration_hours: float = Field(gt=0)
    description: str
    affected_modes: list[TransportMode] = Field(default_factory=list)
    source: str = "simulator"
    scenario: Optional[str] = None


class DisruptionResponse(DisruptionEventSchema):
    incident_id: Optional[str] = None
    duplicate: bool = False


class ImpactSummary(BaseModel):
    affected_shipments: int
    affected_orders: int
    affected_customers: int
    affected_inventory: int = 0
    affected_routes: int = 0
    affected_warehouses: int = 0
    revenue_exposure: float
    estimated_logistics_cost_impact: float
    sla_at_risk: int
    severity: Severity
    severity_reasons: list[str] = Field(default_factory=list)


class AffectedShipmentOut(BaseModel):
    shipment_id: str
    order_id: str
    customer_id: str
    customer_name: str
    customer_priority: str
    product_id: str
    origin: str
    destination: str
    current_node: str
    transport_mode: str
    carrier_id: str
    route_id: str
    quantity: int
    status: str
    order_value: float
    sla_hours: int
    sla_at_risk: bool
    required_delivery_date: str
    expected_arrival_time: str
    estimated_extra_cost: float


class IncidentDetailResponse(BaseModel):
    incident: IncidentSchema
    event: DisruptionEventSchema
    impact: ImpactSummary
    shipments: list[AffectedShipmentOut] = Field(default_factory=list)
    order_ids: list[str] = Field(default_factory=list)
    customer_ids: list[str] = Field(default_factory=list)
    inventory_ids: list[str] = Field(default_factory=list)
    warehouse_ids: list[str] = Field(default_factory=list)
    route_options: list[dict] = Field(default_factory=list)
    selected_actions: list[dict] = Field(default_factory=list)
    inventory_plan: Optional[dict] = None
    approval: Optional[dict] = None
    additional_cost: float = 0
    risk_level: Optional[str] = None
    audit: list[AuditEventSchema] = Field(default_factory=list)
    explanation: Optional[str] = None
    duplicate: bool = False


class IncidentCreateRequest(BaseModel):
    event_id: Optional[str] = None
    event_type: Optional[EventType] = None
    location: Optional[str] = None
    expected_duration_hours: Optional[float] = None
    description: Optional[str] = None
    affected_modes: list[TransportMode] = Field(default_factory=list)
    source: str = "api"


class SimulationRunRequest(BaseModel):
    scenario: Optional[str] = None
    event_type: Optional[EventType] = None
    location: Optional[str] = None
    expected_duration_hours: Optional[float] = None
    description: Optional[str] = None
    affected_modes: list[TransportMode] = Field(default_factory=list)
    severity: Optional[Severity] = None


class ScenarioOut(BaseModel):
    scenario_id: str
    name: str
    event_type: EventType
    location: str
    expected_duration_hours: float
    affected_modes: list[str] = Field(default_factory=list)
    description: str


class DashboardResponse(BaseModel):
    active_incidents: int
    critical_incidents: int
    shipments_at_risk: int
    orders_at_risk: int
    revenue_exposure: float
    additional_logistics_cost: float
    sla_penalty_exposure: float = 0
    pending_approvals: int
    in_transit: int = 0
    delivered_last_90d: int = 0
    corridor: str = "Asia → Singapore → Middle East / Europe"
    network_health_pct: int = 100
    events_processed: int = 0
    executed_incidents: int = 0
    last_sync: datetime | None = None


class ErrorBody(BaseModel):
    code: str
    message: str
    extra: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody
