"""Incident ingest, impact processing, and idempotent disruption handling."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auditlog import write_audit
from app.engines.impact import analyze_impact, mark_at_risk, resolve_affected_modes
from app.errors import AppError
from app.ids import next_id
from app.identity import DEMO_ORG_ID
from app.models import DisruptionEvent, Incident
from app.models.enums import DisruptionStatus, EventType, IncidentStatus
from app.scenarios import SCENARIOS, get_scenario

logger = logging.getLogger(__name__)


def event_fingerprint(
    event_type: str,
    location: str,
    description: str,
    expected_duration_hours: float,
    affected_modes: list[str],
) -> str:
    modes = ",".join(sorted(mode.upper() for mode in affected_modes))
    normalized = " ".join(description.strip().lower().split())
    raw = "|".join(
        [
            event_type.upper(),
            location.strip().lower(),
            normalized,
            str(int(round(expected_duration_hours))),
            modes,
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _explanation(event: DisruptionEvent, incident: Incident, reasons: list[str]) -> str:
    reason_text = "; ".join(reasons) if reasons else "Deterministic triage completed"
    return (
        f"Incident {incident.incident_id} classified as {incident.severity}. "
        f"{event.event_type} at {event.location} for {event.expected_duration_hours:.0f}h. "
        f"{incident.affected_shipment_count} shipments, {incident.affected_order_count} orders, "
        f"{incident.affected_customer_count} customers affected. "
        f"Revenue exposure ${incident.revenue_exposure:,.0f}. "
        f"SLA at risk: {incident.sla_at_risk}. "
        f"Why: {reason_text}."
    )


def ingest_disruption(
    session: Session,
    *,
    event_type: str,
    location: str,
    description: str,
    expected_duration_hours: float,
    affected_modes: list[str] | None = None,
    source: str = "simulator",
    org_id: str = DEMO_ORG_ID,
) -> tuple[DisruptionEvent, bool]:
    try:
        EventType(event_type)
    except ValueError as exc:
        raise AppError("INVALID_EVENT_TYPE", f"Unsupported event_type: {event_type}", 422) from exc

    modes = resolve_affected_modes(event_type, affected_modes)
    fingerprint = event_fingerprint(event_type, location, description, expected_duration_hours, modes)
    existing = session.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.fingerprint == fingerprint,
            DisruptionEvent.org_id == org_id,
        )
    )
    if existing:
        return existing, True

    event = DisruptionEvent(
        event_id=next_id(session, DisruptionEvent, "event_id", "EVT"),
        org_id=org_id,
        event_type=event_type,
        location=location.strip(),
        description=description.strip(),
        expected_duration_hours=expected_duration_hours,
        affected_modes=modes,
        source=source,
        status=DisruptionStatus.OPEN.value,
        fingerprint=fingerprint,
        start_time=_utcnow(),
    )
    session.add(event)
    session.flush()
    return event, False


def ingest_scenario(
    session: Session, scenario_id: str, *, org_id: str = DEMO_ORG_ID
) -> tuple[DisruptionEvent, bool]:
    try:
        spec = get_scenario(scenario_id)
    except KeyError as exc:
        raise AppError("UNKNOWN_SCENARIO", f"Unknown scenario: {scenario_id}", 404) from exc
    return ingest_disruption(
        session,
        event_type=spec["event_type"],
        location=spec["location"],
        description=spec["description"],
        expected_duration_hours=spec["expected_duration_hours"],
        affected_modes=spec.get("affected_modes") or [],
        source="simulator",
        org_id=org_id,
    )


def process_disruption(
    session: Session, event_id: str, *, org_id: str | None = None
) -> Incident:
    statement = select(DisruptionEvent).where(DisruptionEvent.event_id == event_id)
    if org_id is not None:
        statement = statement.where(DisruptionEvent.org_id == org_id)
    event = session.scalar(statement)
    if event is None:
        raise AppError("NOT_FOUND", f"Disruption {event_id} not found", 404)

    existing = session.scalar(select(Incident).where(Incident.event_id == event.event_id))
    if existing and event.status == DisruptionStatus.PROCESSED.value:
        return existing

    event.status = DisruptionStatus.PROCESSING.value
    session.flush()

    result = analyze_impact(
        session,
        event_type=event.event_type,
        location=event.location,
        expected_duration_hours=event.expected_duration_hours,
        affected_modes=event.affected_modes,
    )

    incident = existing or Incident(
        incident_id=next_id(session, Incident, "incident_id", "INC"),
        org_id=event.org_id,
        event_id=event.event_id,
    )
    incident.severity = result.severity
    incident.status = IncidentStatus.OPEN.value
    incident.affected_shipment_count = result.facts.affected_shipments
    incident.affected_order_count = result.facts.affected_orders
    incident.affected_customer_count = result.facts.affected_customers
    incident.revenue_exposure = result.facts.revenue_exposure
    incident.estimated_logistics_cost_impact = result.facts.estimated_logistics_cost_impact
    incident.sla_at_risk = result.facts.sla_at_risk
    incident.impact_snapshot = result.to_snapshot()
    incident.updated_at = _utcnow()
    incident.explanation = _explanation(event, incident, result.severity_reasons)
    event.severity = result.severity
    if existing is None:
        incident.event = event
        session.add(incident)
    session.flush()

    mark_at_risk(session, result)
    event.status = DisruptionStatus.PROCESSED.value

    write_audit(
        session,
        incident_id=incident.incident_id,
        action="INCIDENT_RECEIVED",
        input_summary=f"{event.event_type} at {event.location}",
        output_summary=event.event_id,
        agent_node="ingest_event",
    )
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="INCIDENT_CLASSIFIED",
        reason=incident.severity,
        output_summary="; ".join(result.severity_reasons),
        agent_node="triage_incident",
    )
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="IMPACT_ANALYZED",
        output_summary=(
            f"{incident.affected_shipment_count} shipments, "
            f"revenue ${incident.revenue_exposure:,.0f}, "
            f"SLA at risk {incident.sla_at_risk}"
        ),
        agent_node="analyze_impact",
    )
    from app.pipeline import complete_incident_processing

    complete_incident_processing(session, event, incident, incident.impact_snapshot or {})
    logger.info(
        "disruption_processed",
        extra={
            "incident_id": incident.incident_id,
            "agent_node": "analyze_impact",
            "status": "ok",
        },
    )
    return incident


def process_incident(
    session: Session, incident_id: str, *, org_id: str | None = None
) -> Incident:
    statement = select(Incident).where(Incident.incident_id == incident_id)
    if org_id is not None:
        statement = statement.where(Incident.org_id == org_id)
    incident = session.scalar(statement)
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    return process_disruption(session, incident.event_id, org_id=incident.org_id)


def get_event(session: Session, event_id: str) -> DisruptionEvent:
    event = session.scalars(
        select(DisruptionEvent)
        .options(joinedload(DisruptionEvent.incidents))
        .where(DisruptionEvent.event_id == event_id)
    ).unique().one_or_none()
    if event is None:
        raise AppError("NOT_FOUND", f"Disruption {event_id} not found", 404)
    return event


def get_incident(session: Session, incident_id: str) -> Incident:
    incident = session.scalars(
        select(Incident)
        .options(joinedload(Incident.event), joinedload(Incident.audit_events))
        .where(Incident.incident_id == incident_id)
    ).unique().one_or_none()
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    return incident


def list_scenarios() -> list[dict]:
    return list(SCENARIOS.values())
