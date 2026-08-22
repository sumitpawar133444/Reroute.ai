"""Deterministic incident severity classification."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.geo import is_major_hub
from app.models.enums import EventType, Priority, Severity, TransportMode


@dataclass
class ImpactFacts:
    affected_shipments: int = 0
    affected_orders: int = 0
    affected_customers: int = 0
    revenue_exposure: float = 0.0
    estimated_logistics_cost_impact: float = 0.0
    sla_at_risk: int = 0
    sea_shipments_impacted: int = 0
    critical_customers: int = 0
    high_customers: int = 0
    highest_customer_priority: str | None = None


@dataclass
class SeverityResult:
    severity: Severity
    reasons: list[str] = field(default_factory=list)


def classify_severity(
    facts: ImpactFacts,
    *,
    event_type: str,
    location: str,
    expected_duration_hours: float = 0.0,
) -> SeverityResult:
    reasons: list[str] = []

    if facts.critical_customers > 0 or facts.highest_customer_priority == Priority.CRITICAL.value:
        reasons.append("Critical-priority customers are impacted")
    if facts.revenue_exposure >= 100_000:
        reasons.append(f"Revenue exposure ${facts.revenue_exposure:,.0f} exceeds $100,000")
    if facts.affected_shipments >= 15 and facts.sla_at_risk >= 5:
        reasons.append(
            f"{facts.affected_shipments} shipments affected with {facts.sla_at_risk} SLA risks"
        )
    if (
        event_type == EventType.PORT_CLOSURE.value
        and is_major_hub(location)
        and facts.sea_shipments_impacted > 0
    ):
        reasons.append(f"Major-hub port closure at {location} with sea cargo impacted")

    if reasons:
        return SeverityResult(Severity.CRITICAL, reasons)

    high_reasons: list[str] = []
    if facts.high_customers > 0 or facts.highest_customer_priority == Priority.HIGH.value:
        high_reasons.append("High-priority customers are impacted")
    if facts.revenue_exposure >= 50_000:
        high_reasons.append(f"Revenue exposure ${facts.revenue_exposure:,.0f} exceeds $50,000")
    if facts.sla_at_risk >= 5:
        high_reasons.append(f"{facts.sla_at_risk} orders are at SLA risk")
    if high_reasons:
        return SeverityResult(Severity.HIGH, high_reasons)

    if facts.sla_at_risk >= 1 or facts.affected_shipments >= 3 or expected_duration_hours >= 24:
        medium = []
        if facts.sla_at_risk:
            medium.append("Potential SLA impact")
        if facts.affected_shipments >= 3:
            medium.append("Multiple shipments affected")
        if expected_duration_hours >= 24:
            medium.append(f"Disruption duration {expected_duration_hours:.0f}h")
        return SeverityResult(Severity.MEDIUM, medium or ["Moderate operational disruption"])

    return SeverityResult(
        Severity.LOW,
        ["Minor delay, no material SLA risk, and low financial exposure"],
    )


def max_priority(priorities: list[str]) -> str | None:
    order = {
        Priority.CRITICAL.value: 3,
        Priority.HIGH.value: 2,
        Priority.STANDARD.value: 1,
    }
    ranked = [p for p in priorities if p in order]
    if not ranked:
        return None
    return max(ranked, key=lambda item: order[item])


def count_mode(mode_values: list[str], mode: TransportMode) -> int:
    return sum(1 for value in mode_values if value == mode.value)
