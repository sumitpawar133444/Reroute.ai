from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import can_approve, get_current_user, get_db
from app.api.presenters import incident_detail
from app.errors import AppError
from app.models import Approval, User
from app.pipeline import approve_incident, reject_incident
from app.schemas import ApprovalSchema
from app.schemas.ops import IncidentDetailResponse
from app.services import get_incident

router = APIRouter(
    prefix="/api/approvals",
    tags=["approvals"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[ApprovalSchema])
def list_approvals(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ApprovalSchema]:
    rows = list(
        db.scalars(
            select(Approval)
            .where(Approval.org_id == user.org_id)
            .order_by(Approval.created_at.desc())
        )
    )
    return [ApprovalSchema.model_validate(row) for row in rows]


@router.get("/{approval_id}", response_model=ApprovalSchema)
def get_approval(
    approval_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalSchema:
    row = db.scalar(
        select(Approval).where(
            Approval.approval_id == approval_id, Approval.org_id == user.org_id
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", f"Approval {approval_id} not found", 404)
    return ApprovalSchema.model_validate(row)


@router.post("/{approval_id}/approve", response_model=IncidentDetailResponse)
def approve(
    approval_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(can_approve),
) -> IncidentDetailResponse:
    if (
        db.scalar(
            select(Approval).where(
                Approval.approval_id == approval_id, Approval.org_id == user.org_id
            )
        )
        is None
    ):
        raise AppError("NOT_FOUND", f"Approval {approval_id} not found", 404)
    approval = approve_incident(db, approval_id, actor=user.email)
    return incident_detail(get_incident(db, approval.incident_id))


@router.post("/{approval_id}/reject", response_model=IncidentDetailResponse)
def reject(
    approval_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(can_approve),
) -> IncidentDetailResponse:
    if (
        db.scalar(
            select(Approval).where(
                Approval.approval_id == approval_id, Approval.org_id == user.org_id
            )
        )
        is None
    ):
        raise AppError("NOT_FOUND", f"Approval {approval_id} not found", 404)
    incident = reject_incident(db, approval_id, actor=user.email)
    return incident_detail(get_incident(db, incident.incident_id))
