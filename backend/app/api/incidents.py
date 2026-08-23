from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import can_operate, get_current_user, get_db
from app.api.presenters import incident_detail, incident_schema
from app.errors import AppError
from app.models import Incident, User
from app.schemas import IncidentSchema
from app.schemas.ops import IncidentCreateRequest, IncidentDetailResponse
from app.services import get_incident as load_incident
from app.services import ingest_disruption, process_disruption, process_incident

router = APIRouter(
    prefix="/api/incidents",
    tags=["incidents"],
    dependencies=[Depends(get_current_user)],
)

MAX_LIMIT = 100
DEFAULT_LIMIT = 25


def _apply_pagination(query, limit: int, offset: int):
    return query.limit(min(limit, MAX_LIMIT)).offset(offset)


def _apply_sort(query, model, sort_by: str, sort_desc: bool):
    if not sort_by:
        return query
    col = getattr(model, sort_by, None)
    if col is not None:
        query = query.order_by(col.desc() if sort_desc else col.asc())
    return query


@router.get("", response_model=list[IncidentSchema])
def list_incidents(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("created_at"),
    sort_desc: bool = Query(True),
    status: str | None = Query(None),
    severity: str | None = Query(None),
) -> list[IncidentSchema]:
    query = (
        select(Incident)
        .where(Incident.org_id == user.org_id)
        .options(joinedload(Incident.event))
    )
    if status:
        query = query.where(Incident.status == status)
    if severity:
        query = query.where(Incident.severity == severity)
    query = _apply_sort(query, Incident, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query).unique())
    return [incident_schema(row) for row in rows]


@router.post("", response_model=IncidentDetailResponse)
def create_incident(
    payload: IncidentCreateRequest,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> IncidentDetailResponse:
    if payload.event_id:
        event = db.scalar(
            select(Incident).where(
                Incident.event_id == payload.event_id,
                Incident.org_id == _operator.org_id,
            )
        )
        if event is not None:
            incident = process_disruption(db, payload.event_id)
            return incident_detail(load_incident(db, incident.incident_id))
        from app.models import DisruptionEvent

        if (
            db.scalar(
                select(DisruptionEvent).where(
                    DisruptionEvent.event_id == payload.event_id,
                    DisruptionEvent.org_id == _operator.org_id,
                )
            )
            is None
        ):
            raise AppError("NOT_FOUND", f"Disruption {payload.event_id} not found", 404)
        incident = process_disruption(db, payload.event_id)
        return incident_detail(load_incident(db, incident.incident_id))
    if not (
        payload.event_type
        and payload.location
        and payload.description
        and payload.expected_duration_hours
    ):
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
def get_incident(
    incident_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id, Incident.org_id == user.org_id
        )
    )
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    return incident_detail(load_incident(db, incident_id))


@router.post("/{incident_id}/process", response_model=IncidentDetailResponse)
def process_existing_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> IncidentDetailResponse:
    if (
        db.scalar(
            select(Incident).where(
                Incident.incident_id == incident_id, Incident.org_id == _operator.org_id
            )
        )
        is None
    ):
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    incident = process_incident(db, incident_id)
    return incident_detail(load_incident(db, incident.incident_id))
