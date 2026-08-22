"""Human-readable explanations from stored factors — never chain-of-thought."""

from __future__ import annotations


def explain_recommendation(
    *,
    incident_id: str,
    event_type: str,
    location: str,
    severity: str,
    selected: list[dict],
    rejected_examples: list[dict],
    additional_cost: float,
    approval_required: bool,
    approval_reasons: list[str],
) -> str:
    lines = [
        f"Recommended action for {incident_id} ({severity}).",
        f"{event_type.replace('_', ' ').title()} at {location} makes the current plan unsafe or infeasible.",
    ]
    for item in selected[:8]:
        shipment = item.get("shipment_id", "")
        mode = item.get("mode", "")
        extra = item.get("additional_cost", 0)
        sla = "meets SLA" if item.get("sla_compliant") else "still misses SLA (escalated)"
        lines.append(
            f"Move {shipment} to {mode} via {item.get('route_id')} (carrier {item.get('carrier_name')}). "
            f"Extra cost ${extra:,.0f}; {sla}."
        )
    if rejected_examples:
        lines.append("Why alternatives were rejected:")
        for item in rejected_examples[:8]:
            reason = (item.get("rejection_reasons") or [{}])[0]
            message = reason.get("message") or reason.get("code") or "infeasible"
            lines.append(f"- {item.get('shipment_id')} {item.get('mode')}: {message}")
    lines.append(f"Package additional logistics cost: ${additional_cost:,.0f}.")
    if approval_required:
        lines.append("Human approval is required: " + "; ".join(approval_reasons))
    else:
        lines.append("Cost and risk are within automatic-execution limits.")
    return "\n".join(lines)
