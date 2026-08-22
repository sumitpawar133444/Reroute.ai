"""Append-only audit trail helper."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.ids import next_id
from app.models import AuditEvent
from app.models.enums import ActorType


def write_audit(
    session: Session,
    *,
    incident_id: str | None,
    action: str,
    reason: str | None = None,
    tool_name: str | None = None,
    input_summary: str | None = None,
    output_summary: str | None = None,
    status: str = "OK",
    actor: str = ActorType.SYSTEM.value,
    agent_node: str | None = None,
    trace_id: str | None = None,
    error: str | None = None,
    execution_time_ms: float | None = None,
) -> AuditEvent:
    event = AuditEvent(
        audit_id=next_id(session, AuditEvent, "audit_id", "AUD"),
        incident_id=incident_id,
        timestamp=datetime.now(timezone.utc),
        actor=actor,
        action=action,
        tool_name=tool_name,
        input_summary=input_summary,
        output_summary=output_summary,
        reason=reason,
        status=status,
        agent_node=agent_node,
        trace_id=trace_id,
        error=error,
        execution_time_ms=execution_time_ms,
    )
    session.add(event)
    session.flush()
    return event
