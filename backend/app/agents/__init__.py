"""LangGraph orchestrator with a deterministic fallback runner.

`run_orchestrator` is the single entry point for processing a disruption. It
drives the compiled LangGraph state machine when LangGraph is installed, and
falls back to the equivalent straight-line runner otherwise, so the control
tower keeps operating either way.
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.orm import Session

from app.agents.state import GraphRuntime, SupplyChainState, initial_state
from app.auditlog import write_audit
from app.models import Incident
from app.pipeline import run_disruption_pipeline

logger = logging.getLogger(__name__)

__all__ = ["GraphRuntime", "SupplyChainState", "langgraph_available", "run_orchestrator"]


def langgraph_available() -> bool:
    try:
        import langgraph.graph  # noqa: F401
    except ImportError:
        return False
    return True


def _state_from_incident(
    incident: Incident, event_id: str, trace_id: str, visited: list[str]
) -> SupplyChainState:
    snapshot = incident.impact_snapshot or {}
    approval = snapshot.get("approval") or {}
    return {
        "event_id": event_id,
        "trace_id": trace_id,
        "incident_id": incident.incident_id,
        "severity": incident.severity,
        "additional_cost": snapshot.get("additional_cost", 0.0),
        "risk_level": snapshot.get("risk_level", ""),
        "approval_required": bool(approval.get("required")),
        "approval_reasons": list(approval.get("reasons") or []),
        "incident_status": incident.status,
        "visited": visited,
        "errors": [],
    }


def _run_fallback(session: Session, event_id: str, trace_id: str, org_id: str | None) -> Incident:
    logger.info(
        "orchestrator_fallback",
        extra={"agent_node": "fallback_runner", "trace_id": trace_id, "status": "ok"},
    )
    return run_disruption_pipeline(session, event_id, org_id=org_id)


def run_orchestrator(
    session: Session,
    event_id: str,
    trace_id: str | None = None,
    *,
    org_id: str | None = None,
) -> Incident:
    """Process a disruption end to end and return the resulting incident.

    Returns the ORM `Incident` so existing callers keep the same contract; the
    graph state is recorded on the audit trail rather than returned.
    """
    trace = trace_id or uuid.uuid4().hex[:12]

    if not langgraph_available():
        return _run_fallback(session, event_id, trace, org_id)

    from app.agents.graph import get_compiled_graph

    runtime = GraphRuntime(session=session, org_id=org_id, trace_id=trace)
    try:
        final: SupplyChainState = get_compiled_graph().invoke(
            initial_state(event_id, trace),
            config={"configurable": {"runtime": runtime, "thread_id": trace}},
        )
    except Exception:
        logger.exception(
            "orchestrator_graph_failed",
            extra={"agent_node": "graph", "trace_id": trace, "status": "failed"},
        )
        raise

    incident_id = final.get("incident_id")
    incident = session.get(Incident, incident_id) if incident_id else None
    if incident is None:
        raise RuntimeError(f"Graph completed without an incident for {event_id}")

    if not final.get("already_processed"):
        write_audit(
            session,
            incident_id=incident.incident_id,
            action="GRAPH_COMPLETE",
            agent_node="END",
            trace_id=trace,
            output_summary=" → ".join(final.get("visited") or []),
            reason=incident.status,
        )

    logger.info(
        "orchestrator_complete",
        extra={
            "incident_id": incident.incident_id,
            "agent_node": "END",
            "trace_id": trace,
            "status": "ok",
        },
    )
    return incident
