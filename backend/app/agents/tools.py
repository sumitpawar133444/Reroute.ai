"""Typed tool adapters around deterministic engines."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auditlog import write_audit
from app.config import settings
from app.engines.approval import requires_approval
from app.engines.impact import analyze_impact
from app.engines.inventory import allocate_inventory
from app.engines.routing import generate_route_options
from app.errors import AppError
from app.models import Carrier, Customer, Incident, Notification, Order, Shipment


class ToolError(AppError):
    pass


class ShipmentIdIn(BaseModel):
    shipment_id: str


class LocationIn(BaseModel):
    location: str
    event_type: str = "PORT_CLOSURE"
    expected_duration_hours: float = 24
    affected_modes: list[str] = Field(default_factory=list)


def _tool(session: Session, name: str, incident_id: str | None, org_id: str | None, fn, **kwargs) -> dict[str, Any]:
    try:
        result = fn()
        write_audit(
            session,
            incident_id=incident_id,
            action=f"TOOL_{name.upper()}",
            tool_name=name,
            input_summary=str(kwargs)[:400],
            output_summary=str(result)[:400],
            agent_node="tool_layer",
        )
        return result if isinstance(result, dict) else {"result": result}
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001
        write_audit(
            session,
            incident_id=incident_id,
            action=f"TOOL_{name.upper()}",
            tool_name=name,
            status="FAILED",
            error=str(exc),
            agent_node="tool_layer",
        )
        raise ToolError("TOOL_FAILURE", f"{name} failed: {exc}", 500) from exc


def get_shipment_details(session: Session, shipment_id: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        row = session.get(Shipment, shipment_id)
        if row is None or (org_id and row.org_id != org_id):
            raise ToolError("NOT_FOUND", f"Shipment {shipment_id} not found", 404)
        return {
            "shipment_id": row.shipment_id,
            "origin": row.origin,
            "destination": row.destination,
            "current_node": row.current_node,
            "mode": row.transport_mode,
            "carrier_id": row.carrier_id,
            "route_id": row.route_id,
            "status": row.status,
            "quantity": row.quantity,
        }

    return _tool(session, "get_shipment_details", incident_id, org_id, _run, shipment_id=shipment_id)


def get_order_details(session: Session, order_id: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        row = session.get(Order, order_id)
        if row is None or (org_id and row.org_id != org_id):
            raise ToolError("NOT_FOUND", f"Order {order_id} not found", 404)
        return {
            "order_id": row.order_id,
            "customer_id": row.customer_id,
            "product_id": row.product_id,
            "quantity": row.quantity,
            "order_value": row.order_value,
            "priority": row.priority,
            "sla_hours": row.sla_hours,
            "status": row.status,
        }

    return _tool(session, "get_order_details", incident_id, org_id, _run, order_id=order_id)


def get_customer_priority(session: Session, customer_id: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        row = session.get(Customer, customer_id)
        if row is None or (org_id and row.org_id != org_id):
            raise ToolError("NOT_FOUND", f"Customer {customer_id} not found", 404)
        return {"customer_id": row.customer_id, "name": row.name, "priority": row.priority}

    return _tool(session, "get_customer_priority", incident_id, org_id, _run, customer_id=customer_id)


def get_affected_shipments(session: Session, payload: LocationIn, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        result = analyze_impact(
            session,
            event_type=payload.event_type,
            location=payload.location,
            expected_duration_hours=payload.expected_duration_hours,
            affected_modes=payload.affected_modes,
            org_id=org_id,
        )
        return result.to_snapshot()

    return _tool(session, "get_affected_shipments", incident_id, org_id, _run, **payload.model_dump())


def get_route_options(session: Session, shipment_ids: list[str], event_type: str, location: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        shipments = [session.get(Shipment, item) for item in shipment_ids]
        found = [row for row in shipments if row is not None and (not org_id or row.org_id == org_id)]
        options = generate_route_options(session, found, event_type=event_type, location=location)
        return {"candidates": [item.to_dict() for item in options]}

    return _tool(session, "get_route_options", incident_id, org_id, _run, shipment_ids=shipment_ids)


def get_carrier_rates(session: Session, carrier_id: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        row = session.get(Carrier, carrier_id)
        if row is None or (org_id and row.org_id != org_id):
            raise ToolError("NOT_FOUND", f"Carrier {carrier_id} not found", 404)
        return {"carrier_id": row.carrier_id, "name": row.name, "base_rate": row.base_rate, "capacity": row.capacity}

    return _tool(session, "get_carrier_rates", incident_id, org_id, _run, carrier_id=carrier_id)


def calculate_inventory_transfer(session: Session, location: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        return allocate_inventory(session, disrupted_location=location, org_id=org_id).to_dict()

    return _tool(session, "calculate_inventory_transfer", incident_id, org_id, _run, location=location)


def check_approval_threshold(session: Session, additional_cost: float, risk_level: str, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        gate = requires_approval(additional_cost=additional_cost, risk_level=risk_level, org_id=org_id)
        return {
            "approval_required": gate.approval_required,
            "threshold": settings.approval_cost_threshold,
            "reasons": gate.reasons,
        }
    return _tool(session, "check_approval_threshold", incident_id, org_id, _run, additional_cost=additional_cost, risk_level=risk_level)


class ListOrdersIn(BaseModel):
    limit: int = 25
    status: str | None = None
    priority: str | None = None
    sort_by: str = "order_value"  # order_value, required_delivery_date, order_id
    sort_desc: bool = True


class ListShipmentsIn(BaseModel):
    limit: int = 25
    status: str | None = None
    origin: str | None = None
    destination: str | None = None
    sort_by: str = "expected_arrival_time"
    sort_desc: bool = False


class ListIncidentsIn(BaseModel):
    limit: int = 25
    status: str | None = None
    severity: str | None = None
    sort_by: str = "created_at"
    sort_desc: bool = True


def list_orders(session: Session, payload: ListOrdersIn, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        query = select(Order).where(Order.org_id == (org_id or "ORG-001"))
        if payload.status:
            query = query.where(Order.status == payload.status)
        if payload.priority:
            query = query.where(Order.priority == payload.priority)

        if payload.sort_by == "order_value":
            order_col = Order.order_value
        elif payload.sort_by == "required_delivery_date":
            order_col = Order.required_delivery_date
        else:
            order_col = Order.order_id

        if payload.sort_desc:
            query = query.order_by(order_col.desc())
        else:
            query = query.order_by(order_col.asc())

        query = query.limit(payload.limit)
        rows = session.scalars(query).all()

        return {
            "orders": [
                {
                    "order_id": row.order_id,
                    "customer_id": row.customer_id,
                    "product_id": row.product_id,
                    "quantity": row.quantity,
                    "order_value": row.order_value,
                    "priority": row.priority,
                    "sla_hours": row.sla_hours,
                    "status": row.status,
                    "origin": row.origin,
                    "destination": row.destination,
                    "required_delivery_date": row.required_delivery_date.isoformat(),
                }
                for row in rows
            ],
            "count": len(rows),
        }

    return _tool(session, "list_orders", incident_id, org_id, _run, **payload.model_dump())


def list_shipments(session: Session, payload: ListShipmentsIn, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        query = select(Shipment).where(Shipment.org_id == (org_id or "ORG-001"))
        if payload.status:
            query = query.where(Shipment.status == payload.status)
        if payload.origin:
            query = query.where(Shipment.origin == payload.origin)
        if payload.destination:
            query = query.where(Shipment.destination == payload.destination)

        if payload.sort_by == "expected_arrival_time":
            order_col = Shipment.expected_arrival_time
        elif payload.sort_by == "departure_time":
            order_col = Shipment.departure_time
        else:
            order_col = Shipment.shipment_id

        if payload.sort_desc:
            query = query.order_by(order_col.desc())
        else:
            query = query.order_by(order_col.asc())

        query = query.limit(payload.limit)
        rows = session.scalars(query).all()

        return {
            "shipments": [
                {
                    "shipment_id": row.shipment_id,
                    "order_id": row.order_id,
                    "origin": row.origin,
                    "destination": row.destination,
                    "current_node": row.current_node,
                    "transport_mode": row.transport_mode,
                    "carrier_id": row.carrier_id,
                    "route_id": row.route_id,
                    "quantity": row.quantity,
                    "status": row.status,
                    "expected_arrival_time": row.expected_arrival_time.isoformat(),
                }
                for row in rows
            ],
            "count": len(rows),
        }

    return _tool(session, "list_shipments", incident_id, org_id, _run, **payload.model_dump())


def list_incidents(session: Session, payload: ListIncidentsIn, incident_id: str | None = None, org_id: str | None = None) -> dict:
    def _run():
        from app.models import DisruptionEvent
        query = select(Incident).where(Incident.org_id == (org_id or "ORG-001"))
        if payload.status:
            query = query.where(Incident.status == payload.status)
        if payload.severity:
            query = query.where(Incident.severity == payload.severity)

        if payload.sort_by == "created_at":
            order_col = Incident.created_at
        elif payload.sort_by == "revenue_exposure":
            order_col = Incident.revenue_exposure
        else:
            order_col = Incident.incident_id

        if payload.sort_desc:
            query = query.order_by(order_col.desc())
        else:
            query = query.order_by(order_col.asc())

        query = query.limit(payload.limit)
        rows = session.scalars(query).all()

        return {
            "incidents": [
                {
                    "incident_id": row.incident_id,
                    "event_id": row.event_id,
                    "severity": row.severity,
                    "status": row.status,
                    "affected_shipment_count": row.affected_shipment_count,
                    "affected_order_count": row.affected_order_count,
                    "affected_customer_count": row.affected_customer_count,
                    "revenue_exposure": row.revenue_exposure,
                    "estimated_logistics_cost_impact": row.estimated_logistics_cost_impact,
                    "sla_at_risk": row.sla_at_risk,
                    "explanation": row.explanation,
                    "created_at": row.created_at.isoformat(),
                    "location": row.event.location if row.event else None,
                    "event_type": row.event.event_type if row.event else None,
                }
                for row in rows
            ],
            "count": len(rows),
        }

    return _tool(session, "list_incidents", incident_id, org_id, _run, **payload.model_dump())


def list_notifications(
    session: Session,
    limit: int = 25,
    unread_only: bool = False,
    incident_id: str | None = None,
    org_id: str | None = None,
) -> dict:
    def _run():
        query = select(Notification).where(Notification.org_id == (org_id or "ORG-001"))
        if unread_only:
            query = query.where(Notification.read == False)
        query = query.order_by(Notification.created_at.desc()).limit(limit)
        rows = session.scalars(query).all()

        return {
            "notifications": [
                {
                    "notification_id": row.notification_id,
                    "kind": row.kind,
                    "title": row.title,
                    "body": row.body,
                    "read": row.read,
                    "created_at": row.created_at.isoformat(),
                    "incident_id": row.incident_id,
                }
                for row in rows
            ],
            "count": len(rows),
        }

    return _tool(
        session, "list_notifications", incident_id, org_id, _run, limit=limit, unread_only=unread_only
    )


TOOL_REGISTRY = {
    "get_shipment_details": get_shipment_details,
    "get_order_details": get_order_details,
    "get_customer_priority": get_customer_priority,
    "get_affected_shipments": get_affected_shipments,
    "get_route_options": get_route_options,
    "get_carrier_rates": get_carrier_rates,
    "calculate_inventory_transfer": calculate_inventory_transfer,
    "check_approval_threshold": check_approval_threshold,
    "list_orders": list_orders,
    "list_shipments": list_shipments,
    "list_incidents": list_incidents,
    "list_notifications": list_notifications,
}
