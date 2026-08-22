from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.models import AuditEvent, Incident
from app.schemas import AuditEventSchema

router = APIRouter(tags=["audit"], dependencies=[Depends(get_current_user)])


@router.get("/api/audit/{incident_id}", response_model=list[AuditEventSchema])
def list_audit(incident_id: str, db: Session = Depends(get_db)) -> list[AuditEventSchema]:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    rows = list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.incident_id == incident_id)
            .order_by(AuditEvent.timestamp.asc())
        )
    )
    return [AuditEventSchema.model_validate(row) for row in rows]
