"""Tests for the LangGraph orchestrator: topology, routing, and parity with the fallback."""

import pytest

from app.agents import langgraph_available, run_orchestrator
from app.agents.graph import (
    build_graph,
    get_compiled_graph,
    route_after_approval_gate,
    route_after_ingest,
)
from app.agents.state import GraphRuntime, initial_state
from app.models.enums import IncidentStatus, Severity
from app.pipeline import run_disruption_pipeline
from app.seed import seed_database
from app.services import ingest_scenario

pytestmark = pytest.mark.skipif(not langgraph_available(), reason="langgraph is not installed")

EXPECTED_NODES = {
    "ingest_event",
    "analyze_impact",
    "generate_route_options",
    "validate_constraints",
    "optimize_decision",
    "check_approval_requirement",
    "await_human_approval",
    "execute_plan",
}


def _invoke(session, event_id, trace="test"):
    runtime = GraphRuntime(session=session, trace_id=trace)
    return get_compiled_graph().invoke(
        initial_state(event_id, trace),
        config={"configurable": {"runtime": runtime, "thread_id": trace}},
    )


def test_graph_exposes_every_pipeline_stage_as_a_node():
    assert EXPECTED_NODES.issubset(set(build_graph().nodes))


def test_conditional_edge_functions_are_pure():
    assert route_after_ingest({"already_processed": True}) == "already_processed"
    assert route_after_ingest({"already_processed": False}) == "continue"
    assert route_after_approval_gate({"approval_required": True}) == "escalate"
    assert route_after_approval_gate({"approval_required": False}) == "execute"


def test_singapore_walks_the_full_graph_and_stops_at_the_hitl_gate(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")

    final = _invoke(session, event.event_id)

    assert final["visited"] == [
        "ingest_event",
        "analyze_impact",
        "generate_route_options",
        "validate_constraints",
        "optimize_decision",
        "check_approval_requirement",
        "await_human_approval",
    ]
    assert final["severity"] == Severity.CRITICAL.value
    assert final["approval_required"] is True
    assert final["executed"] is False
    assert final["incident_status"] == IncidentStatus.AWAITING_APPROVAL.value
    # The gate must fire on cost and on risk, and must not auto-execute.
    assert final["additional_cost"] > 50_000
    assert any("exceeds" in reason for reason in final["approval_reasons"])


def test_constraints_run_before_optimization_and_reject_with_reasons(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")

    final = _invoke(session, event.event_id)

    assert final["route_option_count"] > 0
    assert final["rejected_options"] > 0
    assert final["rejected_options"] < final["route_option_count"]


def test_already_processed_event_short_circuits_at_ingest(session):
    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    _invoke(session, event.event_id, trace="first")

    second = _invoke(session, event.event_id, trace="second")

    assert second["already_processed"] is True
    assert second["visited"] == ["ingest_event"]


def test_graph_and_fallback_produce_the_same_decision(session, tmp_path):
    """The deterministic fallback must stay a true mirror of the graph."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.models.base import Base

    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    graph_incident = run_orchestrator(session, event.event_id)

    engine = create_engine(f"sqlite:///{(tmp_path / 'fallback.db').as_posix()}", future=True)
    Base.metadata.create_all(bind=engine)
    other = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)()
    try:
        seed_database(other)
        fallback_event, _ = ingest_scenario(other, "singapore_port_closure")
        fallback_incident = run_disruption_pipeline(other, fallback_event.event_id)

        assert graph_incident.severity == fallback_incident.severity
        assert graph_incident.status == fallback_incident.status
        assert graph_incident.estimated_logistics_cost_impact == pytest.approx(
            fallback_incident.estimated_logistics_cost_impact
        )
        assert graph_incident.affected_shipment_count == fallback_incident.affected_shipment_count
    finally:
        other.close()
        engine.dispose()


def test_orchestrator_falls_back_when_langgraph_is_missing(session, monkeypatch):
    """An unavailable LangGraph must not stop the control tower."""
    from app import agents

    monkeypatch.setattr(agents, "langgraph_available", lambda: False)

    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    incident = agents.run_orchestrator(session, event.event_id)

    assert incident.severity == Severity.CRITICAL.value
    assert incident.status == IncidentStatus.AWAITING_APPROVAL.value
    assert incident.estimated_logistics_cost_impact > 50_000


def test_run_orchestrator_records_the_node_path_on_the_audit_trail(session):
    from sqlalchemy import select

    from app.models import AuditEvent

    seed_database(session)
    event, _ = ingest_scenario(session, "singapore_port_closure")
    incident = run_orchestrator(session, event.event_id, trace_id="trace-abc")

    row = session.scalar(
        select(AuditEvent).where(
            AuditEvent.incident_id == incident.incident_id,
            AuditEvent.action == "GRAPH_COMPLETE",
        )
    )
    assert row is not None
    assert row.trace_id == "trace-abc"
    assert "check_approval_requirement" in (row.output_summary or "")
