from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.identity import ensure_identity
from app.models import Notification, User

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

MAX_LIMIT = 100
DEFAULT_LIMIT = 25


def _apply_pagination(query, limit: int, offset: int):
    return query.limit(min(limit, MAX_LIMIT)).offset(offset)


class NotificationOut(BaseModel):
    notification_id: str
    kind: str
    title: str
    body: str
    incident_id: str | None
    read: bool
    created_at: datetime


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
) -> list[NotificationOut]:
    ensure_identity(db)
    query = (
        select(Notification)
        .where(Notification.org_id == user.org_id)
        .where((Notification.user_id.is_(None)) | (Notification.user_id == user.user_id))
        .order_by(Notification.created_at.desc())
    )
    if unread_only:
        query = query.where(Notification.read == False)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [NotificationOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationOut:
    row = db.get(Notification, notification_id)
    if row is None or row.org_id != user.org_id:
        raise AppError("NOT_FOUND", f"Notification {notification_id} not found", 404)
    row.read = True
    db.flush()
    return NotificationOut.model_validate(row, from_attributes=True)
