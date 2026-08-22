from __future__ import annotations

from app.models import Incident
from app.models.enums import Severity
from app.schemas import AuditEventSchema, DisruptionEventSchema, IncidentSchema
from app.schemas.ops import AffectedShipmentOut, ImpactSummary, IncidentDetailResponse


def incident_schema(incident: Incident) -> IncidentSchema:
    payload = IncidentSchema.model_validate(incident)
    event = incident.event
    if event is None:
        return payload
    return payload.model_copy(update={"location": event.location, "event_type": event.event_type})


def incident_detail(incident: Incident, *, duplicate: bool = False) -> IncidentDetailResponse:
    snapshot = incident.impact_snapshot or {}
    shipments = [AffectedShipmentOut.model_validate(row) for row in snapshot.get("shipments", [])]
    impact = ImpactSummary(
        affected_shipments=snapshot.get("affected_shipments", incident.affected_shipment_count),
        affected_orders=snapshot.get("affected_orders", incident.affected_order_count),
        affected_customers=snapshot.get("affected_customers", incident.affected_customer_count),
        affected_inventory=snapshot.get("affected_inventory", 0),
        affected_routes=snapshot.get("affected_routes", 0),
        affected_warehouses=snapshot.get("affected_warehouses", 0),
        revenue_exposure=snapshot.get("revenue_exposure", incident.revenue_exposure),
        estimated_logistics_cost_impact=snapshot.get(
            "estimated_logistics_cost_impact", incident.estimated_logistics_cost_impact
        ),
        sla_at_risk=snapshot.get("sla_at_risk", incident.sla_at_risk),
        severity=Severity(snapshot.get("severity", incident.severity)),
        severity_reasons=snapshot.get("severity_reasons", []),
    )
    audit = sorted(incident.audit_events, key=lambda row: row.timestamp)
    return IncidentDetailResponse(
        incident=incident_schema(incident),
        event=DisruptionEventSchema.model_validate(incident.event),
        impact=impact,
        shipments=shipments,
        order_ids=snapshot.get("order_ids", []),
        customer_ids=snapshot.get("customer_ids", []),
        inventory_ids=snapshot.get("inventory_ids", []),
        warehouse_ids=snapshot.get("warehouse_ids", []),
        route_options=snapshot.get("route_options", []),
        selected_actions=snapshot.get("selected", []),
        inventory_plan=snapshot.get("inventory_plan"),
        approval=snapshot.get("approval"),
        additional_cost=snapshot.get("additional_cost", incident.estimated_logistics_cost_impact),
        risk_level=snapshot.get("risk_level"),
        audit=[AuditEventSchema.model_validate(row) for row in audit],
        explanation=incident.explanation,
        duplicate=duplicate,
    )
