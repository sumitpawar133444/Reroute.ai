"""End-to-end control-tower pipeline: impact → routes → constraints → score → HITL.

The stages are exposed as discrete functions (`plan_route_options`,
`apply_route_constraints`, `optimize_and_gate`) so the LangGraph orchestrator in
`app.agents` can drive them as individual nodes. `run_optimization` composes the
same three stages for callers that want the whole sequence in one step.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auditlog import write_audit
from app.engines.approval import requires_approval, risk_bucket
from app.engines.constraints import apply_constraints
from app.engines.explanation import explain_recommendation
from app.engines.impact import ImpactResult, analyze_impact, mark_at_risk
from app.engines.inventory import allocate_inventory
from app.engines.optimizer import (
    ScoredCandidate,
    score_candidates,
    select_best_per_shipment,
)
from app.engines.routing import RouteCandidate, generate_route_options
from app.errors import AppError
from app.identity import load_org_policy
from app.ids import next_id as make_id
from app.integrations import get_carrier_executor, get_warehouse_executor
from app.models import (
    Approval,
    Decision,
    DisruptionEvent,
    Incident,
    InventoryTransfer,
    Notification,
    Order,
    Organization,
    Route,
    Shipment,
)
from app.models.enums import (
    ApprovalStatus,
    DisruptionStatus,
    EventType,
    ExecutionStatus,
    IncidentStatus,
    Priority,
)


def _shipments_for_ids(session: Session, shipment_ids: list[str]) -> list[Shipment]:
    if not shipment_ids:
        return []
    return list(
        session.scalars(
            select(Shipment)
            .options(
                joinedload(Shipment.route),
                joinedload(Shipment.order).joinedload(Order.customer),
                joinedload(Shipment.order).joinedload(Order.product),
            )
            .where(Shipment.shipment_id.in_(shipment_ids))
        ).unique()
    )


def _priority_for(shipment: Shipment) -> str:
    if shipment.order and shipment.order.customer:
        return shipment.order.customer.priority
    if shipment.order:
        return shipment.order.priority
    return Priority.STANDARD.value


def _reserve_shared_capacity(
    session: Session,
    shipment_map: dict[str, Shipment],
    scored_all: list[ScoredCandidate],
    selected: dict[str, ScoredCandidate],
) -> None:
    remaining: dict[str, int] = {}
    for route in session.scalars(select(Route)):
        remaining[route.route_id] = route.available_capacity
    ranked = sorted(
        selected.items(),
        key=lambda item: (
            0 if _priority_for(shipment_map[item[0]]) == Priority.CRITICAL.value else 1,
            item[0],
        ),
    )
    for shipment_id, winner in ranked:
        shipment = shipment_map[shipment_id]
        route_id = winner.candidate.route_id
        if route_id and remaining.get(route_id, 0) >= shipment.quantity:
            remaining[route_id] -= shipment.quantity
            continue
        alternatives = [
            row
            for row in scored_all
            if row.candidate.shipment_id == shipment_id and row.candidate.overall_feasible
        ]
        alternatives.sort(key=lambda row: row.overall_score, reverse=True)
        reassigned = False
        for option in alternatives:
            option_id = option.candidate.route_id
            if option_id and remaining.get(option_id, 0) >= shipment.quantity:
                winner.selected = False
                winner.status = "Feasible"
                option.selected = True
                option.status = "Selected"
                selected[shipment_id] = option
                remaining[option_id] -= shipment.quantity
                reassigned = True
                break
        if not reassigned:
            winner.candidate.rejection_reasons.append(
                {"code": "CAPACITY", "message": "Insufficient remaining capacity after higher-priority assignments"}
            )


def load_disruption_event(
    session: Session, event_id: str, org_id: str | None = None
) -> DisruptionEvent:
    statement = select(DisruptionEvent).where(DisruptionEvent.event_id == event_id)
    if org_id is not None:
        statement = statement.where(DisruptionEvent.org_id == org_id)
    event = session.scalar(statement)
    if event is None:
        raise AppError("NOT_FOUND", f"Disruption {event_id} not found", 404)
    return event


def find_incident_for_event(session: Session, event: DisruptionEvent) -> Incident | None:
    return session.scalar(select(Incident).where(Incident.event_id == event.event_id))


def is_already_processed(event: DisruptionEvent, incident: Incident | None) -> bool:
    """Idempotency guard — re-running the same scenario must not duplicate work."""
    return bool(incident and event.status == DisruptionStatus.PROCESSED.value)


def build_explanation(event: DisruptionEvent, incident: Incident, reasons: list[str]) -> str:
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


def triage_and_persist_incident(
    session: Session, event: DisruptionEvent, existing: Incident | None = None
) -> tuple[Incident, ImpactResult]:
    """Severity + impact stage. Creates or refreshes the incident record."""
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
        incident_id=make_id(session, Incident, "incident_id", "INC"),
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
    incident.updated_at = datetime.now(timezone.utc)
    incident.explanation = build_explanation(event, incident, result.severity_reasons)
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
    return incident, result


@dataclass
class RoutingStage:
    """Carries route candidates between the routing, constraint, and scoring stages."""

    policy: Organization
    shipments: list[Shipment] = field(default_factory=list)
    shipment_map: dict[str, Shipment] = field(default_factory=dict)
    candidates: dict[str, list[RouteCandidate]] = field(default_factory=dict)
    constrained: bool = False

    @property
    def candidate_count(self) -> int:
        return sum(len(group) for group in self.candidates.values())

    @property
    def rejected_count(self) -> int:
        return sum(
            1
            for group in self.candidates.values()
            for candidate in group
            if candidate.rejection_reasons
        )


def plan_route_options(
    session: Session,
    incident: Incident,
    event: DisruptionEvent,
    shipment_ids: list[str],
    *,
    exclude_route_ids: set[str] | None = None,
) -> RoutingStage:
    """Stage 1 — generate Air/Sea/Rail/Road candidates for every affected shipment."""
    shipments = _shipments_for_ids(session, shipment_ids)
    policy = load_org_policy(session, incident.org_id)
    raw = generate_route_options(
        session,
        shipments,
        event_type=event.event_type,
        location=event.location,
        affected_modes=event.affected_modes,
        max_budget_overhead=policy.max_budget_overhead,
    )
    if exclude_route_ids:
        for candidate in raw:
            if candidate.route_id in exclude_route_ids:
                candidate.overall_feasible = False
                candidate.rejection_reasons.append(
                    {"code": "EXCLUDED", "message": "Previously rejected recommendation"}
                )

    by_shipment: dict[str, list[RouteCandidate]] = {}
    for candidate in raw:
        by_shipment.setdefault(candidate.shipment_id, []).append(candidate)

    return RoutingStage(
        policy=policy,
        shipments=shipments,
        shipment_map={row.shipment_id: row for row in shipments},
        candidates=by_shipment,
    )


def apply_route_constraints(stage: RoutingStage) -> RoutingStage:
    """Stage 2 — hard feasibility rules. The LLM cannot reach or bypass this stage."""
    constrained: dict[str, list[RouteCandidate]] = {}
    for shipment_id, group in stage.candidates.items():
        shipment = stage.shipment_map[shipment_id]
        constrained[shipment_id] = apply_constraints(
            group,
            customer_priority=_priority_for(shipment),
            max_budget_overhead=stage.policy.max_budget_overhead,
        )
    stage.candidates = constrained
    stage.constrained = True
    return stage


def optimize_and_gate(
    session: Session,
    incident: Incident,
    event: DisruptionEvent,
    stage: RoutingStage,
) -> dict:
    """Stage 3 — score survivors, reserve capacity, then apply the HITL gate."""
    policy = stage.policy
    scored_all: list[ScoredCandidate] = []
    selected: dict[str, ScoredCandidate] = {}
    for shipment_id, group in stage.candidates.items():
        shipment = stage.shipment_map[shipment_id]
        scored = score_candidates(group, customer_priority=_priority_for(shipment))
        winners = select_best_per_shipment(scored)
        scored_all.extend(scored)
        selected.update(winners)

    _reserve_shared_capacity(session, stage.shipment_map, scored_all, selected)

    shipments = stage.shipments
    selected_payload = [item.to_dict() for item in selected.values()]
    additional_cost = round(sum(item.candidate.additional_cost for item in selected.values()), 2)
    max_risk = max((item.candidate.risk_score for item in selected.values()), default=0.0)
    risk_level = risk_bucket(max_risk, incident.severity)
    gate = requires_approval(
        additional_cost=additional_cost,
        risk_level=risk_level,
        threshold=policy.approval_cost_threshold,
    )

    inventory_plan = None
    if event.event_type == EventType.SUPPLIER_OUTAGE.value:
        inventory_plan = allocate_inventory(
            session,
            disrupted_location=event.location,
            allow_safety_stock_breach=policy.allow_safety_stock_breach,
        ).to_dict()

    rejected = [
        item.to_dict()
        for item in scored_all
        if not item.selected and item.candidate.rejection_reasons
    ]
    explanation = explain_recommendation(
        incident_id=incident.incident_id,
        event_type=event.event_type,
        location=event.location,
        severity=incident.severity,
        selected=selected_payload,
        rejected_examples=rejected,
        additional_cost=additional_cost,
        approval_required=gate.approval_required,
        approval_reasons=gate.reasons,
    )
    sla_hits = sum(1 for item in selected.values() if item.candidate.sla_compliant)
    sla_recovery = round(100.0 * sla_hits / max(len(selected), 1), 1)
    return {
        "route_options": [item.to_dict() for item in scored_all],
        "selected": selected_payload,
        "additional_cost": additional_cost,
        "risk_level": risk_level,
        "approval": {
            "required": gate.approval_required,
            "reasons": gate.reasons,
            "sla_recovery_pct": sla_recovery,
        },
        "inventory_plan": inventory_plan,
        "explanation": explanation,
        "no_feasible_route": any(
            not item.candidate.overall_feasible and item.selected for item in selected.values()
        )
        or (bool(shipments) and not selected),
    }


def run_optimization(
    session: Session,
    incident: Incident,
    event: DisruptionEvent,
    shipment_ids: list[str],
    *,
    exclude_route_ids: set[str] | None = None,
) -> dict:
    """Run the three optimization stages in sequence.

    The LangGraph orchestrator calls the stages individually so each one becomes a
    node with its own audit record; this helper keeps the single-call form for
    replanning and any other caller that does not need node-level granularity.
    """
    stage = plan_route_options(
        session,
        incident,
        event,
        shipment_ids,
        exclude_route_ids=exclude_route_ids,
    )
    stage = apply_route_constraints(stage)
    return optimize_and_gate(session, incident, event, stage)


def persist_decisions(session: Session, incident: Incident, optimization: dict) -> list[Decision]:
    existing = list(session.scalars(select(Decision).where(Decision.incident_id == incident.incident_id)))
    for row in existing:
        session.delete(row)
    session.flush()
    decisions: list[Decision] = []
    approval_required = optimization["approval"]["required"]
    for item in optimization["selected"]:
        decision = Decision(
            decision_id=make_id(session, Decision, "decision_id", "DEC"),
            org_id=incident.org_id,
            incident_id=incident.incident_id,
            shipment_id=item.get("shipment_id"),
            recommended_action=f"Reroute to {item.get('mode')} via {item.get('route_id')}",
            selected_mode=item.get("mode"),
            selected_route=item.get("route_id"),
            additional_cost=item.get("additional_cost") or 0,
            expected_delay_hours=item.get("duration_hours") or 0,
            sla_compliant=bool(item.get("sla_compliant")),
            risk_score=item.get("risk_score") or 0,
            approval_required=approval_required,
            approval_status=ApprovalStatus.PENDING.value if approval_required else ApprovalStatus.NOT_REQUIRED.value,
            execution_status=ExecutionStatus.BLOCKED.value if approval_required else ExecutionStatus.PENDING.value,
            reason="; ".join(optimization["approval"]["reasons"]) or "Best feasible option after constraints",
            alternatives=[
                option
                for option in optimization["route_options"]
                if option.get("shipment_id") == item.get("shipment_id")
            ],
        )
        session.add(decision)
        session.flush()
        decisions.append(decision)
    return decisions


def persist_approval(session: Session, incident: Incident, optimization: dict) -> Approval | None:
    existing = list(session.scalars(select(Approval).where(Approval.incident_id == incident.incident_id)))
    for row in existing:
        if row.status == ApprovalStatus.PENDING.value:
            session.delete(row)
    session.flush()
    if not optimization["approval"]["required"]:
        return None
    selected = optimization["selected"]
    summary = "; ".join(
        f"{item.get('shipment_id')} → {item.get('mode')}" for item in selected[:6]
    ) or "No feasible automatic reroute"
    approval = Approval(
        approval_id=make_id(session, Approval, "approval_id", "APR"),
        org_id=incident.org_id,
        incident_id=incident.incident_id,
        additional_cost=optimization["additional_cost"],
        risk_level=optimization["risk_level"],
        recommended_action=summary,
        sla_recovery_pct=optimization["approval"]["sla_recovery_pct"],
        reason="; ".join(optimization["approval"]["reasons"]),
        status=ApprovalStatus.PENDING.value,
    )
    session.add(approval)
    session.flush()
    session.add(
        Notification(
            notification_id=make_id(session, Notification, "notification_id", "NTF"),
            org_id=incident.org_id,
            user_id=None,
            kind="APPROVAL_REQUIRED",
            title="Human approval required",
            body=(
                f"{incident.incident_id}: extra cost ${approval.additional_cost:,.0f}. "
                f"{approval.reason}"
            ),
            incident_id=incident.incident_id,
        )
    )
    session.flush()
    return approval


def audit_route_options(session: Session, incident: Incident, optimization: dict) -> None:
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="ROUTE_OPTIONS_GENERATED",
        output_summary=f"{len(optimization['route_options'])} candidates across Air/Sea/Rail/Road",
        agent_node="generate_route_options",
        tool_name="get_route_options",
    )


def audit_constraints(session: Session, incident: Incident, rejected_count: int) -> None:
    if not rejected_count:
        return
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="CONSTRAINTS_APPLIED",
        output_summary=f"{rejected_count} options rejected with reasons",
        agent_node="validate_constraints",
        tool_name="check_sla",
    )


def audit_optimization(session: Session, incident: Incident, optimization: dict) -> None:
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="OPTIMIZATION_COMPLETE",
        output_summary=f"Additional cost ${optimization['additional_cost']:,.0f}",
        agent_node="optimize_decision",
        tool_name="optimize_routes",
    )


def rejected_option_count(optimization: dict) -> int:
    return sum(1 for item in optimization["route_options"] if item.get("rejection_reasons"))


def needs_human_approval(optimization: dict) -> bool:
    """The HITL gate, re-checked here rather than trusted from the UI or agent."""
    return bool(optimization["approval"]["required"] or optimization.get("no_feasible_route"))


def persist_inventory_transfers(session: Session, incident: Incident, optimization: dict) -> None:
    plan = optimization.get("inventory_plan")
    if not plan:
        return
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="INVENTORY_ALLOCATED",
        output_summary=f"Allocated {plan.get('total_allocated')} units",
        agent_node="optimize_decision",
        tool_name="allocate_inventory",
    )
    for product in plan.get("products", []):
        for transfer in product.get("transfers", []):
            session.add(
                InventoryTransfer(
                    transfer_id=make_id(session, InventoryTransfer, "transfer_id", "TRN"),
                    org_id=incident.org_id,
                    incident_id=incident.incident_id,
                    product_id=product["product_id"],
                    from_warehouse_id=transfer["from_warehouse_id"],
                    to_warehouse_id=transfer["to_warehouse_id"],
                    quantity=transfer["quantity"],
                    transfer_cost=transfer["transfer_cost"],
                    duration_hours=transfer["duration_hours"],
                    status=ExecutionStatus.BLOCKED.value
                    if optimization["approval"]["required"]
                    else ExecutionStatus.PENDING.value,
                )
            )
            session.flush()


def persist_optimization_outcome(
    session: Session,
    incident: Incident,
    optimization: dict,
    impact_snapshot: dict | None = None,
) -> Approval | None:
    """Write the plan to the incident, decisions, approvals, and inventory transfers."""
    snapshot = dict(impact_snapshot if impact_snapshot is not None else (incident.impact_snapshot or {}))
    snapshot.update(optimization)
    incident.impact_snapshot = snapshot
    incident.estimated_logistics_cost_impact = optimization["additional_cost"]
    incident.explanation = optimization["explanation"]
    persist_decisions(session, incident, optimization)
    return persist_approval(session, incident, optimization)


def escalate_for_approval(
    session: Session,
    incident: Incident,
    optimization: dict,
    approval: Approval | None,
) -> Incident:
    """Terminal HITL branch — block execution and wait for a coordinator."""
    incident.status = IncidentStatus.AWAITING_APPROVAL.value
    if optimization.get("no_feasible_route") and not approval:
        persist_approval(
            session,
            incident,
            {
                **optimization,
                "approval": {
                    "required": True,
                    "reasons": ["No feasible route — escalate to human"],
                    "sla_recovery_pct": optimization["approval"]["sla_recovery_pct"],
                },
            },
        )
        incident.impact_snapshot["approval"]["required"] = True
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="HUMAN_APPROVAL_REQUIRED",
        reason="; ".join(optimization["approval"]["reasons"]) or "Escalated",
        agent_node="check_approval_requirement",
        tool_name="request_human_approval",
    )
    return incident


def auto_execute_plan(session: Session, incident: Incident) -> Incident:
    """Autonomous branch — only reachable when cost and risk are below the HITL gate."""
    incident.status = IncidentStatus.APPROVED.value
    return execute_incident_actions(session, incident)


def complete_incident_processing(session: Session, event: DisruptionEvent, incident: Incident, impact_snapshot: dict) -> Incident:
    """Deterministic fallback for the LangGraph orchestrator.

    Runs the identical stages in a straight line so the control tower keeps
    working if LangGraph is unavailable.
    """
    optimization = run_optimization(
        session,
        incident,
        event,
        impact_snapshot.get("shipment_ids") or [],
    )
    approval = persist_optimization_outcome(session, incident, optimization, impact_snapshot)

    audit_route_options(session, incident, optimization)
    audit_constraints(session, incident, rejected_option_count(optimization))
    audit_optimization(session, incident, optimization)
    persist_inventory_transfers(session, incident, optimization)

    if needs_human_approval(optimization):
        return escalate_for_approval(session, incident, optimization, approval)
    return auto_execute_plan(session, incident)


def run_disruption_pipeline(
    session: Session, event_id: str, *, org_id: str | None = None
) -> Incident:
    """Deterministic fallback runner used when LangGraph is unavailable.

    Executes the same stages, in the same order, as the compiled graph.
    """
    event = load_disruption_event(session, event_id, org_id)
    existing = find_incident_for_event(session, event)
    if is_already_processed(event, existing):
        return existing

    incident, result = triage_and_persist_incident(session, event, existing)
    return complete_incident_processing(session, event, incident, result.to_snapshot())


def execute_incident_actions(session: Session, incident: Incident, *, actor: str = "SYSTEM") -> Incident:
    decisions = list(session.scalars(select(Decision).where(Decision.incident_id == incident.incident_id)))
    for decision in decisions:
        if decision.execution_status == ExecutionStatus.EXECUTED.value:
            continue
        if not decision.selected_route or not decision.shipment_id or not decision.selected_mode:
            decision.execution_status = ExecutionStatus.FAILED.value
            continue
        shipment = session.get(Shipment, decision.shipment_id)
        if shipment is None:
            decision.execution_status = ExecutionStatus.FAILED.value
            continue
        try:
            get_carrier_executor().reroute(
                session,
                shipment=shipment,
                route_id=decision.selected_route,
                carrier_id=next(
                    (
                        option.get("carrier_id")
                        for option in (decision.alternatives or [])
                        if option.get("selected") or option.get("route_id") == decision.selected_route
                    ),
                    shipment.carrier_id,
                ),
                mode=decision.selected_mode,
                duration_hours=decision.expected_delay_hours,
            )
        except AppError as exc:
            decision.execution_status = ExecutionStatus.FAILED.value
            write_audit(
                session,
                incident_id=incident.incident_id,
                action="REROUTE_FAILED",
                output_summary=str(exc),
                status="FAILED",
                error=str(exc),
                agent_node="execute",
                tool_name="execute_reroute",
                actor=actor,
            )
            continue
        decision.execution_status = ExecutionStatus.EXECUTED.value
        decision.approval_status = ApprovalStatus.APPROVED.value
        write_audit(
            session,
            incident_id=incident.incident_id,
            action="REROUTE_EXECUTED",
            output_summary=f"{decision.shipment_id} → {decision.selected_mode} {decision.selected_route}",
            agent_node="execute",
            tool_name="execute_reroute",
            actor=actor,
        )

    transfers = list(
        session.scalars(select(InventoryTransfer).where(InventoryTransfer.incident_id == incident.incident_id))
    )
    for transfer in transfers:
        get_warehouse_executor().transfer(
            session,
            from_warehouse_id=transfer.from_warehouse_id,
            to_warehouse_id=transfer.to_warehouse_id,
            product_id=transfer.product_id,
            quantity=transfer.quantity,
        )
        transfer.status = ExecutionStatus.EXECUTED.value
    incident.status = IncidentStatus.EXECUTED.value
    incident.updated_at = datetime.now(timezone.utc)
    session.flush()
    return incident


def approve_incident(session: Session, approval_id: str, *, actor: str = "coordinator") -> Approval:
    approval = session.get(Approval, approval_id)
    if approval is None:
        raise AppError("NOT_FOUND", f"Approval {approval_id} not found", 404)
    if approval.status != ApprovalStatus.PENDING.value:
        raise AppError("INVALID_APPROVAL", f"Approval {approval_id} is {approval.status}", 409)
    approval.status = ApprovalStatus.APPROVED.value
    approval.actor = actor
    approval.decided_at = datetime.now(timezone.utc)
    incident = session.get(Incident, approval.incident_id)
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {approval.incident_id} not found", 404)
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="COORDINATOR_APPROVED",
        actor=actor,
        agent_node="human_approval",
    )
    execute_incident_actions(session, incident, actor=actor)
    return approval


def reject_incident(session: Session, approval_id: str, *, actor: str = "coordinator") -> Incident:
    approval = session.get(Approval, approval_id)
    if approval is None:
        raise AppError("NOT_FOUND", f"Approval {approval_id} not found", 404)
    if approval.status != ApprovalStatus.PENDING.value:
        raise AppError("INVALID_APPROVAL", f"Approval {approval_id} is {approval.status}", 409)
    approval.status = ApprovalStatus.REJECTED.value
    approval.actor = actor
    approval.decided_at = datetime.now(timezone.utc)
    incident = session.get(Incident, approval.incident_id)
    event = session.get(DisruptionEvent, incident.event_id) if incident else None
    if incident is None or event is None:
        raise AppError("NOT_FOUND", "Incident for approval not found", 404)
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="COORDINATOR_REJECTED",
        actor=actor,
        agent_node="human_approval",
    )
    excluded = {
        decision.selected_route
        for decision in session.scalars(select(Decision).where(Decision.incident_id == incident.incident_id))
        if decision.selected_route
    }
    snapshot = incident.impact_snapshot or {}
    optimization = run_optimization(
        session,
        incident,
        event,
        snapshot.get("shipment_ids") or [],
        exclude_route_ids=excluded,
    )
    snapshot.update(optimization)
    incident.impact_snapshot = snapshot
    incident.estimated_logistics_cost_impact = optimization["additional_cost"]
    incident.explanation = optimization["explanation"]
    persist_decisions(session, incident, optimization)
    persist_approval(session, incident, optimization)
    incident.status = IncidentStatus.AWAITING_APPROVAL.value
    incident.updated_at = datetime.now(timezone.utc)
    write_audit(
        session,
        incident_id=incident.incident_id,
        action="REPLAN_COMPLETE",
        output_summary="Generated a replacement plan after rejection",
        agent_node="replan",
    )
    return incident
