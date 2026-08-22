from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.models import AuditEvent, Incident, User
from app.schemas import AuditEventSchema

router = APIRouter(tags=["audit"], dependencies=[Depends(get_current_user)])


@router.get("/api/audit", response_model=list[AuditEventSchema])
def list_audit_events(
    incident_id: str | None = Query(default=None),
    actor: str | None = Query(default=None),
    action: str | None = Query(default=None),
    tool: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AuditEventSchema]:
    stmt = select(AuditEvent).where(AuditEvent.org_id == user.org_id)
    if incident_id:
        stmt = stmt.where(AuditEvent.incident_id == incident_id)
    if actor:
        stmt = stmt.where(AuditEvent.actor == actor)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    if tool:
        stmt = stmt.where(AuditEvent.tool_name == tool)
    rows = list(db.scalars(stmt.order_by(AuditEvent.timestamp.desc()).limit(300)))
    return [AuditEventSchema.model_validate(row) for row in rows]


@router.get("/api/audit/{incident_id}", response_model=list[AuditEventSchema])
def list_audit(
    incident_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AuditEventSchema]:
    incident = db.scalar(
        select(Incident).where(
            Incident.incident_id == incident_id, Incident.org_id == user.org_id
        )
    )
    if incident is None:
        raise AppError("NOT_FOUND", f"Incident {incident_id} not found", 404)
    rows = list(
        db.scalars(
            select(AuditEvent)
            .where(
                AuditEvent.incident_id == incident_id, AuditEvent.org_id == user.org_id
            )
            .order_by(AuditEvent.timestamp.asc())
        )
    )
    return [AuditEventSchema.model_validate(row) for row in rows]
