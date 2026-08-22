"""Hard constraint validation. The LLM cannot bypass these rules."""

from __future__ import annotations

from copy import deepcopy

from app.engines.routing import RouteCandidate
from app.models.enums import Priority, TransportMode


HARD_CODES = {"NO_ROUTE", "CLOSED_NODE", "HAZMAT_AIR_FORBIDDEN", "ROUTE_HAZMAT", "CARRIER_HAZMAT", "HAZMAT_CLASS", "CAPACITY"}


def apply_constraints(
    candidates: list[RouteCandidate],
    *,
    customer_priority: str = Priority.STANDARD.value,
    max_budget_overhead: float = 75_000,
) -> list[RouteCandidate]:
    """Annotate feasibility. SLA/budget become hard rejects unless every option fails them."""
    by_shipment: dict[str, list[RouteCandidate]] = {}
    for candidate in candidates:
        by_shipment.setdefault(candidate.shipment_id, []).append(deepcopy(candidate))

    validated: list[RouteCandidate] = []
    for shipment_id, group in by_shipment.items():
        for candidate in group:
            hard = [reason for reason in candidate.rejection_reasons if reason["code"] in HARD_CODES]
            candidate.overall_feasible = (
                candidate.route_id is not None
                and candidate.carrier_id is not None
                and candidate.hazmat_compliant
                and candidate.capacity_available
                and not candidate.uses_closed_node
                and not any(reason["code"] == "CLOSED_NODE" for reason in candidate.rejection_reasons)
            )
            if hard and candidate.overall_feasible:
                candidate.overall_feasible = False

        hard_ok = [item for item in group if item.overall_feasible]
        sla_ok = [item for item in hard_ok if item.sla_compliant]
        budget_ok = [item for item in (sla_ok or hard_ok) if item.budget_compliant]

        if sla_ok:
            for item in group:
                if item.overall_feasible and not item.sla_compliant:
                    item.overall_feasible = False
                    if not any(reason["code"] == "SLA" for reason in item.rejection_reasons):
                        item.rejection_reasons.append({"code": "SLA", "message": "Fails required delivery window"})
        else:
            for item in hard_ok:
                if not any(reason["code"] == "SLA_BREACH_ESCALATE" for reason in item.rejection_reasons):
                    item.rejection_reasons.append(
                        {
                            "code": "SLA_BREACH_ESCALATE",
                            "message": "All alternatives miss SLA; keep least-risk option for human review",
                        }
                    )

        if budget_ok:
            for item in group:
                if item.overall_feasible and not item.budget_compliant:
                    item.overall_feasible = False
        else:
            for item in group:
                if item.overall_feasible and not item.budget_compliant:
                    if not any(reason["code"] == "BUDGET_ESCALATE" for reason in item.rejection_reasons):
                        item.rejection_reasons.append(
                            {
                                "code": "BUDGET_ESCALATE",
                                "message": f"All options exceed ${max_budget_overhead:,.0f} overhead; human approval required",
                            }
                        )

        if customer_priority == Priority.CRITICAL.value:
            for item in group:
                if item.mode == TransportMode.AIR.value:
                    item.notes = (item.notes + " CRITICAL customer: SLA weighted over cost").strip()

        validated.extend(group)
    return validated
