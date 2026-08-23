"""Human-in-the-loop gate. extra cost > 50000 or HIGH/CRITICAL risk requires approval."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import settings
from app.models.enums import Severity


HIGH_RISK = {Severity.HIGH.value, Severity.CRITICAL.value}


def risk_bucket(risk_score: float, incident_severity: str) -> str:
    if incident_severity in HIGH_RISK:
        return incident_severity
    if risk_score >= 0.40:
        return Severity.HIGH.value
    if risk_score >= 0.22:
        return Severity.MEDIUM.value
    return Severity.LOW.value


@dataclass
class ApprovalDecision:
    approval_required: bool
    additional_cost: float
    risk_level: str
    reasons: list[str]


def requires_approval(
    *,
    additional_cost: float,
    risk_level: str,
    threshold: float | None = None,
    org_id: str | None = None,  # Accepted for API consistency; not used in logic
) -> ApprovalDecision:
    limit = settings.approval_cost_threshold if threshold is None else threshold
    reasons: list[str] = []
    # Strictly greater than the threshold. $50,000 does not trip cost-based HITL.
    if additional_cost > limit:
        reasons.append(f"Additional cost ${additional_cost:,.0f} exceeds ${limit:,.0f}")
    if risk_level in HIGH_RISK:
        reasons.append(f"Risk level is {risk_level}")
    return ApprovalDecision(
        approval_required=bool(reasons),
        additional_cost=additional_cost,
        risk_level=risk_level,
        reasons=reasons,
    )
