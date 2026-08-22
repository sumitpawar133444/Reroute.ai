from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models import Approval, AuditEvent, Connector, Customer, Incident, Order, Shipment, User
from app.models.enums import ApprovalStatus, IncidentStatus, OrderStatus, Severity, ShipmentStatus
from app.schemas.ops import DashboardResponse

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])

ACTIVE_STATUSES = {
    IncidentStatus.OPEN.value,
    IncidentStatus.PROCESSING.value,
    IncidentStatus.AWAITING_APPROVAL.value,
    IncidentStatus.ESCALATED.value,
    IncidentStatus.APPROVED.value,
}

SLA_PENALTY_RATE = {
    "GOLD": 0.08,
    "SILVER": 0.04,
    "BRONZE": 0.02,
}

CORRIDOR = "Asia → Singapore → Middle East / Europe"


@router.get("", response_model=DashboardResponse)
def get_dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> DashboardResponse:
    incidents = list(db.scalars(select(Incident)))
    active = [row for row in incidents if row.status in ACTIVE_STATUSES]
    delayed = db.scalar(
        select(func.count()).select_from(Shipment).where(
            Shipment.status.in_([ShipmentStatus.DELAYED.value, ShipmentStatus.BLOCKED.value])
        )
    ) or 0
    in_transit = db.scalar(
        select(func.count()).select_from(Shipment).where(Shipment.status == ShipmentStatus.IN_TRANSIT.value)
    ) or 0
    delivered = db.scalar(
        select(func.count()).select_from(Shipment).where(Shipment.status == ShipmentStatus.DELIVERED.value)
    ) or 0
    at_risk_orders = list(db.scalars(select(Order).where(Order.status == OrderStatus.AT_RISK.value)))
    customers = {row.customer_id: row.sla_tier for row in db.scalars(select(Customer))}
    sla_penalty = 0.0
    for order in at_risk_orders:
        rate = SLA_PENALTY_RATE.get(customers.get(order.customer_id, "SILVER"), 0.04)
        sla_penalty += order.order_value * rate
    pending = db.scalar(
        select(func.count()).select_from(Approval).where(Approval.status == ApprovalStatus.PENDING.value)
    ) or 0
    critical = sum(1 for row in active if row.severity == Severity.CRITICAL.value)
    events_processed = db.scalar(select(func.count()).select_from(AuditEvent)) or 0
    executed = sum(1 for row in incidents if row.status == IncidentStatus.EXECUTED.value)
    moving = int(in_transit) + int(delayed)
    delay_ratio = (int(delayed) / moving) if moving else 0.0
    health = 100.0 - min(100.0, delay_ratio * 45 + critical * 8 + int(pending) * 2)
    last_connector = db.scalar(
        select(func.max(Connector.last_heartbeat)).where(Connector.org_id == user.org_id)
    )
    last_audit = db.scalar(
        select(func.max(AuditEvent.timestamp)).where(AuditEvent.org_id == user.org_id)
    )
    stamps = []
    for value in (last_connector, last_audit):
        if value is None:
            continue
        stamps.append(value if value.tzinfo else value.replace(tzinfo=timezone.utc))
    last_sync = max(stamps) if stamps else datetime.now(timezone.utc)
    return DashboardResponse(
        active_incidents=len(active),
        critical_incidents=critical,
        shipments_at_risk=int(delayed),
        orders_at_risk=len(at_risk_orders),
        revenue_exposure=round(sum(row.revenue_exposure for row in active), 2),
        additional_logistics_cost=round(sum(row.estimated_logistics_cost_impact for row in active), 2),
        sla_penalty_exposure=round(sla_penalty, 2),
        pending_approvals=int(pending),
        in_transit=int(in_transit),
        delivered_last_90d=int(delivered),
        corridor=CORRIDOR,
        network_health_pct=int(round(max(0.0, health))),
        events_processed=int(events_processed),
        executed_incidents=executed,
        last_sync=last_sync,
    )
