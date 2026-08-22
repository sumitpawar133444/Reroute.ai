"""LangGraph orchestrator with a deterministic fallback runner."""

from __future__ import annotations

import uuid
from typing import Any, TypedDict

from sqlalchemy.orm import Session

from app.auditlog import write_audit
from app.services import process_disruption


class SupplyChainState(TypedDict, total=False):
    trace_id: str
    event_id: str
    incident_id: str
    severity: str
    approval_required: bool
    execution_status: str
    errors: list[str]


def _fallback(session: Session, event_id: str, trace_id: str) -> SupplyChainState:
    incident = process_disruption(session, event_id)
    snapshot = incident.impact_snapshot or {}
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="GRAPH_COMPLETE",
        agent_node="END",
        trace_id=trace_id,
        output_summary=incident.status,
    )
    return {
        "trace_id": trace_id,
        "event_id": event_id,
        "incident_id": incident.incident_id,
        "severity": incident.severity,
        "approval_required": bool((snapshot.get("approval") or {}).get("required")),
        "execution_status": incident.status,
        "errors": [],
    }


def run_orchestrator(session: Session, event_id: str, trace_id: str | None = None) -> SupplyChainState:
    trace = trace_id or uuid.uuid4().hex[:12]
    try:
        from langgraph.graph import END, StateGraph
    except Exception:
        return _fallback(session, event_id, trace)

    def ingest(state: SupplyChainState) -> SupplyChainState:
        return {**state, "trace_id": trace, "event_id": event_id}

    def process(state: SupplyChainState) -> SupplyChainState:
        return {**state, **_fallback(session, event_id, trace)}

    graph = StateGraph(dict)
    graph.add_node("ingest_event", ingest)
    graph.add_node("run_pipeline", process)
    graph.set_entry_point("ingest_event")
    graph.add_edge("ingest_event", "run_pipeline")
    graph.add_edge("run_pipeline", END)
    compiled = graph.compile()
    return compiled.invoke({"event_id": event_id, "trace_id": trace, "errors": []})
