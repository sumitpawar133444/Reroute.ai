"""Rank feasible candidates after hard constraints."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import settings
from app.engines.routing import RouteCandidate
from app.models.enums import Priority


@dataclass
class ScoredCandidate:
    candidate: RouteCandidate
    cost_score: float
    sla_score: float
    transit_score: float
    risk_score: float
    priority_score: float
    overall_score: float
    selected: bool
    status: str

    def to_dict(self) -> dict:
        payload = self.candidate.to_dict()
        payload.update(
            {
                "cost_score": self.cost_score,
                "sla_score": self.sla_score,
                "transit_score": self.transit_score,
                "risk_score_normalized": self.risk_score,
                "priority_score": self.priority_score,
                "overall_score": self.overall_score,
                "selected": self.selected,
                "status": self.status,
            }
        )
        return payload


def _priority_weights(priority: str) -> dict[str, float]:
    weights = {
        "sla": settings.opt_weight_sla,
        "cost": settings.opt_weight_cost,
        "transit": settings.opt_weight_transit,
        "priority": settings.opt_weight_priority,
        "risk": settings.opt_weight_risk,
    }
    if priority == Priority.CRITICAL.value:
        weights["sla"] += 0.15
        weights["cost"] = max(0.05, weights["cost"] - 0.15)
    elif priority == Priority.STANDARD.value:
        weights["sla"] = max(0.05, weights["sla"] - 0.10)
        weights["cost"] += 0.10
    total = sum(weights.values()) or 1.0
    return {key: value / total for key, value in weights.items()}


def _minmax(values: list[float], invert: bool = False) -> list[float]:
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi == lo:
        return [1.0 for _ in values]
    scaled = [(item - lo) / (hi - lo) for item in values]
    if invert:
        return [1.0 - item for item in scaled]
    return scaled


def score_candidates(
    candidates: list[RouteCandidate],
    *,
    customer_priority: str = Priority.STANDARD.value,
) -> list[ScoredCandidate]:
    if not candidates:
        return []
    costs = [item.additional_cost for item in candidates]
    durations = [item.duration_hours or 9999 for item in candidates]
    risks = [item.risk_score for item in candidates]
    cost_scores = _minmax(costs, invert=True)
    transit_scores = _minmax(durations, invert=True)
    risk_scores = _minmax(risks, invert=True)
    weights = _priority_weights(customer_priority)
    scored: list[ScoredCandidate] = []
    for index, candidate in enumerate(candidates):
        sla_score = 1.0 if candidate.sla_compliant else 0.15
        priority_score = {"CRITICAL": 1.0, "HIGH": 0.7, "STANDARD": 0.4}.get(customer_priority, 0.4)
        if candidate.mode == "AIR" and customer_priority == Priority.CRITICAL.value:
            priority_score = 1.0
        overall = (
            weights["sla"] * sla_score
            + weights["cost"] * cost_scores[index]
            + weights["transit"] * transit_scores[index]
            + weights["priority"] * priority_score
            + weights["risk"] * risk_scores[index]
        )
        status = "Rejected"
        if candidate.overall_feasible:
            status = "Feasible"
        elif candidate.rejection_reasons:
            status = f"Rejected — {candidate.rejection_reasons[0]['code']}"
        scored.append(
            ScoredCandidate(
                candidate=candidate,
                cost_score=round(cost_scores[index], 4),
                sla_score=round(sla_score, 4),
                transit_score=round(transit_scores[index], 4),
                risk_score=round(risk_scores[index], 4),
                priority_score=round(priority_score, 4),
                overall_score=round(overall, 4),
                selected=False,
                status=status,
            )
        )

    feasible = [item for item in scored if item.candidate.overall_feasible]
    pool = feasible or scored
    best = max(pool, key=lambda item: item.overall_score)
    best.selected = True
    best.status = "Selected"
    return scored


def select_best_per_shipment(
    scored: list[ScoredCandidate],
) -> dict[str, ScoredCandidate]:
    chosen: dict[str, ScoredCandidate] = {}
    by_shipment: dict[str, list[ScoredCandidate]] = {}
    for item in scored:
        by_shipment.setdefault(item.candidate.shipment_id, []).append(item)
    for shipment_id, group in by_shipment.items():
        for item in group:
            item.selected = False
            if item.candidate.overall_feasible:
                item.status = "Feasible"
            elif item.candidate.rejection_reasons:
                item.status = f"Rejected — {item.candidate.rejection_reasons[0]['code']}"
        feasible = [item for item in group if item.candidate.overall_feasible]
        pool = feasible or group
        winner = max(pool, key=lambda item: item.overall_score)
        winner.selected = True
        winner.status = "Selected"
        chosen[shipment_id] = winner
    return chosen
