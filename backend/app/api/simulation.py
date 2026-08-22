from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import can_operate, get_current_user, get_db
from app.api.presenters import incident_detail
from app.errors import AppError
from app.schemas.ops import IncidentDetailResponse, ScenarioOut, SimulationRunRequest
from app.services import get_incident, ingest_disruption, ingest_scenario, list_scenarios, process_disruption

router = APIRouter(prefix="/api/simulation", tags=["simulation"], dependencies=[Depends(get_current_user)])


@router.get("/scenarios", response_model=list[ScenarioOut])
def scenarios() -> list[ScenarioOut]:
    return [ScenarioOut.model_validate(row) for row in list_scenarios()]


@router.post("/run", response_model=IncidentDetailResponse)
def run_simulation(
    payload: SimulationRunRequest,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> IncidentDetailResponse:
    if payload.scenario:
        event, duplicate = ingest_scenario(db, payload.scenario)
    else:
        if not (payload.event_type and payload.location and payload.description and payload.expected_duration_hours):
            raise AppError(
                "INVALID_SIMULATION",
                "Provide a scenario name or a full disruption payload",
                422,
            )
        event, duplicate = ingest_disruption(
            db,
            event_type=payload.event_type.value,
            location=payload.location,
            description=payload.description,
            expected_duration_hours=payload.expected_duration_hours,
            affected_modes=[mode.value for mode in payload.affected_modes],
            source="simulator",
        )
    incident = process_disruption(db, event.event_id)
    return incident_detail(get_incident(db, incident.incident_id), duplicate=duplicate)
