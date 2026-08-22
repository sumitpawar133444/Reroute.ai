from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.identity import ensure_identity
from app.models import Connector, User

router = APIRouter(prefix="/api/connectors", tags=["connectors"])


class ConnectorOut(BaseModel):
    connector_id: str
    provider: str
    display_name: str
    status: str
    capabilities: list[Any]
    last_heartbeat: datetime | None
    notes: str


@router.get("", response_model=list[ConnectorOut])
def list_connectors(
    _user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ConnectorOut]:
    ensure_identity(db)
    rows = list(
        db.scalars(
            select(Connector)
            .where(Connector.org_id == _user.org_id)
            .order_by(Connector.connector_id)
        )
    )
    return [ConnectorOut.model_validate(row, from_attributes=True) for row in rows]


@router.get("/{connector_id}", response_model=ConnectorOut)
def get_connector(
    connector_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConnectorOut:
    row = db.scalar(
        select(Connector).where(
            Connector.connector_id == connector_id, Connector.org_id == _user.org_id
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", f"Connector {connector_id} not found", 404)
    return ConnectorOut.model_validate(row, from_attributes=True)
