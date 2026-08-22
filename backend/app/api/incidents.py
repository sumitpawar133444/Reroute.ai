from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import can_operate, get_current_user, get_db
from app.api.presenters import incident_detail, incident_schema
from app.models import Incident
from app.schemas import IncidentSchema
from app.schemas.ops import IncidentCreateRequest, IncidentDetailResponse
from app.services import ingest_disruption, process_disruption, process_incident
from app.services import get_incident as load_incident
from app.errors import AppError

router = APIRouter(prefix="/api/incidents", tags=["incidents"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[IncidentSchema])
def list_incidents(db: Session = Depends(get_db)) -> list[IncidentSchema]:
    rows = list(
        db.scalars(select(Incident).options(joinedload(Incident.event)).order_by(Incident.created_at.desc())).unique()
    )
    return [incident_schema(row) for row in rows]


@router.post("", response_model=IncidentDetailResponse)
def create_incident(
    payload: IncidentCreateRequest,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> IncidentDetailResponse:
    if payload.event_id:
        incident = process_disruption(db, payload.event_id)
        return incident_detail(load_incident(db, incident.incident_id))
    if not (payload.event_type and payload.location and payload.description and payload.expected_duration_hours):
        raise AppError(
            "INVALID_INCIDENT",
            "Provide event_id or a full disruption payload (event_type, location, description, expected_duration_hours)",
            422,
        )
    event, duplicate = ingest_disruption(
        db,
        event_type=payload.event_type.value,
        location=payload.location,
        description=payload.description,
        expected_duration_hours=payload.expected_duration_hours,
        affected_modes=[mode.value for mode in payload.affected_modes],
        source=payload.source,
    )
    incident = process_disruption(db, event.event_id)
    return incident_detail(load_incident(db, incident.incident_id), duplicate=duplicate)


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
def get_incident(incident_id: str, db: Session = Depends(get_db)) -> IncidentDetailResponse:
    return incident_detail(load_incident(db, incident_id))


@router.post("/{incident_id}/process", response_model=IncidentDetailResponse)
def process_existing_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> IncidentDetailResponse:
    incident = process_incident(db, incident_id)
    return incident_detail(load_incident(db, incident.incident_id))
