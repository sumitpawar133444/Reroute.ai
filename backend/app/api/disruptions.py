from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import can_operate, get_current_user, get_db
from app.models import DisruptionEvent, User
from app.schemas.ops import DisruptionCreateRequest, DisruptionResponse
from app.services import get_event, ingest_disruption, process_disruption

router = APIRouter(
    prefix="/api/disruptions",
    tags=["disruptions"],
    dependencies=[Depends(get_current_user)],
)


def to_disruption_response(
    event: DisruptionEvent, *, duplicate: bool = False
) -> DisruptionResponse:
    incident_id = event.incidents[0].incident_id if event.incidents else None
    return DisruptionResponse.model_validate(event).model_copy(
        update={"incident_id": incident_id, "duplicate": duplicate}
    )


@router.post("", response_model=DisruptionResponse, status_code=status.HTTP_201_CREATED)
def create_disruption(
    payload: DisruptionCreateRequest,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> DisruptionResponse:
    event, duplicate = ingest_disruption(
        db,
        event_type=payload.event_type.value,
        location=payload.location,
        description=payload.description,
        expected_duration_hours=payload.expected_duration_hours,
        affected_modes=[mode.value for mode in payload.affected_modes],
        source=payload.source,
    )
    return to_disruption_response(event, duplicate=duplicate)


@router.get("", response_model=list[DisruptionResponse])
def list_disruptions(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[DisruptionResponse]:
    rows = list(
        db.scalars(
            select(DisruptionEvent)
            .where(DisruptionEvent.org_id == user.org_id)
            .order_by(DisruptionEvent.start_time.desc())
        )
    )
    return [to_disruption_response(event) for event in rows]


@router.get("/{event_id}", response_model=DisruptionResponse)
def get_disruption(
    event_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> DisruptionResponse:
    event = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.event_id == event_id, DisruptionEvent.org_id == user.org_id
        )
    )
    if event is None:
        from app.errors import AppError

        raise AppError("NOT_FOUND", f"Disruption {event_id} not found", 404)
    return to_disruption_response(event)


@router.post("/{event_id}/process", response_model=DisruptionResponse)
def process_event(
    event_id: str,
    db: Session = Depends(get_db),
    _operator=Depends(can_operate),
) -> DisruptionResponse:
    event = db.scalar(
        select(DisruptionEvent).where(
            DisruptionEvent.event_id == event_id,
            DisruptionEvent.org_id == _operator.org_id,
        )
    )
    if event is None:
        from app.errors import AppError

        raise AppError("NOT_FOUND", f"Disruption {event_id} not found", 404)
    incident = process_disruption(db, event_id)
    return to_disruption_response(get_event(db, incident.event_id))
