"""Typed state and runtime context for the LangGraph supply-chain orchestrator."""

from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from sqlalchemy.orm import Session

from app.pipeline import RoutingStage


@dataclass
class GraphRuntime:
    """Per-invocation resources handed to nodes through the LangGraph config.

    The database session is deliberately kept out of the graph state. State is
    data that flows between nodes; the session is a request-scoped resource that
    must not be checkpointed or serialized.
    """

    session: Session
    org_id: str | None = None
    trace_id: str = ""


class SupplyChainState(TypedDict, total=False):
    """State passed between graph nodes.

    Every key a node returns must be declared here — LangGraph drops keys that
    are absent from the schema.
    """

    # Inputs
    event_id: str
    trace_id: str

    # ingest_event
    incident_id: str
    already_processed: bool

    # analyze_impact
    severity: str
    affected_shipments: int
    affected_orders: int
    affected_customers: int
    revenue_exposure: float
    sla_at_risk: int
    shipment_ids: list[str]
    impact_snapshot: dict[str, Any]

    # generate_route_options -> validate_constraints -> optimize_decision
    stage: RoutingStage | None
    optimization: dict[str, Any] | None
    route_option_count: int
    rejected_options: int

    # check_approval_requirement
    additional_cost: float
    risk_level: str
    approval_required: bool
    approval_reasons: list[str]
    approval_id: str | None
    no_feasible_route: bool

    # Terminal branches
    incident_status: str
    executed: bool

    # Accumulated across the run
    visited: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]


def initial_state(event_id: str, trace_id: str) -> SupplyChainState:
    return {
        "event_id": event_id,
        "trace_id": trace_id,
        "visited": [],
        "errors": [],
    }
