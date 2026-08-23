"""Graph nodes for the supply-chain orchestrator.

Every node is a thin coordinator: it moves state forward and delegates all
numeric and feasibility work to the deterministic engines in `app.engines` via
`app.pipeline`. No node computes cost, SLA, capacity, or risk itself, and no
node may bypass the constraint or approval stages.
"""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.agents.state import GraphRuntime, SupplyChainState
from app.errors import AppError
from app.models import Approval
from app.pipeline import (
    apply_route_constraints,
    audit_constraints,
    audit_optimization,
    audit_route_options,
    auto_execute_plan,
    escalate_for_approval,
    find_incident_for_event,
    is_already_processed,
    load_disruption_event,
    needs_human_approval,
    optimize_and_gate,
    persist_inventory_transfers,
    persist_optimization_outcome,
    plan_route_options,
    rejected_option_count,
    triage_and_persist_incident,
)

logger = logging.getLogger(__name__)


def get_runtime(config: dict[str, Any] | None) -> GraphRuntime:
    runtime = (config or {}).get("configurable", {}).get("runtime")
    if not isinstance(runtime, GraphRuntime):
        raise AppError("GRAPH_RUNTIME_MISSING", "Graph runtime was not supplied", 500)
    return runtime


def _event_and_incident(runtime: GraphRuntime, state: SupplyChainState):
    event = load_disruption_event(runtime.session, state["event_id"], runtime.org_id)
    incident = find_incident_for_event(runtime.session, event)
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident for {state['event_id']} not found", 404)
    return event, incident


def ingest_event(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Entry node. Resolves the disruption and enforces the idempotency guard."""
    runtime = get_runtime(config)
    event = load_disruption_event(runtime.session, state["event_id"], runtime.org_id)
    existing = find_incident_for_event(runtime.session, event)

    if is_already_processed(event, existing):
        return {
            "visited": ["ingest_event"],
            "already_processed": True,
            "incident_id": existing.incident_id,
            "severity": existing.severity,
            "incident_status": existing.status,
        }

    return {"visited": ["ingest_event"], "already_processed": False}


def analyze_impact(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Severity classification and blast-radius calculation from live records."""
    runtime = get_runtime(config)
    event = load_disruption_event(runtime.session, state["event_id"], runtime.org_id)
    existing = find_incident_for_event(runtime.session, event)
    incident, result = triage_and_persist_incident(runtime.session, event, existing)
    snapshot = result.to_snapshot()

    return {
        "visited": ["analyze_impact"],
        "incident_id": incident.incident_id,
        "severity": incident.severity,
        "affected_shipments": incident.affected_shipment_count,
        "affected_orders": incident.affected_order_count,
        "affected_customers": incident.affected_customer_count,
        "revenue_exposure": incident.revenue_exposure,
        "sla_at_risk": incident.sla_at_risk,
        "shipment_ids": snapshot.get("shipment_ids") or [],
        "impact_snapshot": snapshot,
    }


def generate_route_options(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Build Air/Sea/Rail/Road candidates for every affected shipment."""
    runtime = get_runtime(config)
    event, incident = _event_and_incident(runtime, state)
    stage = plan_route_options(
        runtime.session,
        incident,
        event,
        state.get("shipment_ids") or [],
    )
    return {
        "visited": ["generate_route_options"],
        "stage": stage,
        "route_option_count": stage.candidate_count,
    }


def validate_constraints(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Hard feasibility rules: hazmat, closed nodes, capacity, SLA, budget."""
    stage = state.get("stage")
    if stage is None:
        raise AppError("GRAPH_STATE_INVALID", "Route options missing before constraints", 500)
    stage = apply_route_constraints(stage)
    return {
        "visited": ["validate_constraints"],
        "stage": stage,
        "rejected_options": stage.rejected_count,
    }


def optimize_decision(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Score the survivors, reserve capacity, and persist the resulting plan."""
    runtime = get_runtime(config)
    event, incident = _event_and_incident(runtime, state)
    stage = state.get("stage")
    if stage is None or not stage.constrained:
        raise AppError("GRAPH_STATE_INVALID", "Constraints must run before optimization", 500)

    optimization = optimize_and_gate(runtime.session, incident, event, stage)
    approval = persist_optimization_outcome(
        runtime.session,
        incident,
        optimization,
        state.get("impact_snapshot"),
    )

    audit_route_options(runtime.session, incident, optimization)
    audit_constraints(runtime.session, incident, rejected_option_count(optimization))
    audit_optimization(runtime.session, incident, optimization)
    persist_inventory_transfers(runtime.session, incident, optimization)

    return {
        "visited": ["optimize_decision"],
        "optimization": optimization,
        "additional_cost": optimization["additional_cost"],
        "risk_level": optimization["risk_level"],
        "approval_id": approval.approval_id if approval else None,
    }


def check_approval_requirement(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Evaluate the HITL gate. This node decides which terminal branch runs."""
    optimization = state.get("optimization")
    if optimization is None:
        raise AppError("GRAPH_STATE_INVALID", "Optimization missing before approval gate", 500)

    gate = optimization["approval"]
    return {
        "visited": ["check_approval_requirement"],
        "approval_required": needs_human_approval(optimization),
        "approval_reasons": list(gate.get("reasons") or []),
        "no_feasible_route": bool(optimization.get("no_feasible_route")),
    }


def await_human_approval(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Terminal HITL branch. Execution stays blocked until a coordinator decides.

    The graph deliberately ends here instead of using a LangGraph interrupt: the
    approval arrives in a separate HTTP request, and the pending `Approval` row
    is the durable source of truth rather than a graph checkpoint.
    """
    runtime = get_runtime(config)
    _, incident = _event_and_incident(runtime, state)
    approval_id = state.get("approval_id")
    approval = runtime.session.get(Approval, approval_id) if approval_id else None
    escalate_for_approval(runtime.session, incident, state["optimization"], approval)
    return {
        "visited": ["await_human_approval"],
        "incident_status": incident.status,
        "executed": False,
    }


def execute_plan(state: SupplyChainState, config: RunnableConfig) -> SupplyChainState:
    """Autonomous branch. Only reachable below the cost and risk thresholds."""
    runtime = get_runtime(config)
    _, incident = _event_and_incident(runtime, state)
    auto_execute_plan(runtime.session, incident)
    return {
        "visited": ["execute_plan"],
        "incident_status": incident.status,
        "executed": True,
    }
