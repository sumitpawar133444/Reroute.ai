"""Predefined disruption scenarios for the Control Tower simulator."""

from __future__ import annotations

from app.models.enums import EventType, TransportMode

SCENARIOS: dict[str, dict] = {
    "singapore_port_closure": {
        "scenario_id": "singapore_port_closure",
        "name": "Singapore Port Closure",
        "event_type": EventType.PORT_CLOSURE.value,
        "location": "Singapore",
        "expected_duration_hours": 48,
        "affected_modes": [TransportMode.SEA.value],
        "description": "Singapore port temporarily closed due to severe weather.",
    },
    "dubai_weather": {
        "scenario_id": "dubai_weather",
        "name": "Dubai Weather Disruption",
        "event_type": EventType.WEATHER_ANOMALY.value,
        "location": "Dubai",
        "expected_duration_hours": 18,
        "affected_modes": [TransportMode.AIR.value, TransportMode.ROAD.value],
        "description": "Sandstorm and severe weather disrupting air and road movements around Dubai.",
    },
    "supplier_outage": {
        "scenario_id": "supplier_outage",
        "name": "Supplier Outage",
        "event_type": EventType.SUPPLIER_OUTAGE.value,
        "location": "Shanghai",
        "expected_duration_hours": 72,
        "affected_modes": [],
        "description": "Shanghai East China DC / supplier node unavailable; replenishment halted.",
    },
    "carrier_delay": {
        "scenario_id": "carrier_delay",
        "name": "Carrier Delay",
        "event_type": EventType.CARRIER_DELAY.value,
        "location": "CAR-010",
        "expected_duration_hours": 36,
        "affected_modes": [TransportMode.SEA.value],
        "description": "Ocean Network Express reporting systemic sea-network delay.",
    },
    "high_cost_critical": {
        "scenario_id": "high_cost_critical",
        "name": "High-cost critical shipment disruption",
        "event_type": EventType.PORT_CLOSURE.value,
        "location": "Singapore",
        "expected_duration_hours": 72,
        "affected_modes": [TransportMode.SEA.value],
        "description": "Extended Singapore port shutdown threatening high-value critical customer shipments.",
    },
}


def get_scenario(scenario_id: str) -> dict:
    key = scenario_id.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "singapore": "singapore_port_closure",
        "port_closure": "singapore_port_closure",
        "dubai": "dubai_weather",
        "weather": "dubai_weather",
        "supplier": "supplier_outage",
        "carrier": "carrier_delay",
    }
    resolved = SCENARIOS.get(key) or SCENARIOS.get(aliases.get(key, ""), None)
    if not resolved:
        raise KeyError(scenario_id)
    return dict(resolved)
