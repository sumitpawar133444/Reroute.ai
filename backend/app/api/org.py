from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import can_admin, get_current_user, get_db
from app.errors import AppError
from app.identity import load_org_policy
from app.models import Organization, User

router = APIRouter(prefix="/api/org", tags=["organization"])


class OrgPolicyOut(BaseModel):
    org_id: str
    name: str
    plan: str
    approval_cost_threshold: float
    max_budget_overhead: float
    allow_safety_stock_breach: bool


class OrgPolicyUpdate(BaseModel):
    name: str | None = None
    approval_cost_threshold: float | None = Field(default=None, gt=0)
    max_budget_overhead: float | None = Field(default=None, gt=0)
    allow_safety_stock_breach: bool | None = None


def _out(org: Organization) -> OrgPolicyOut:
    return OrgPolicyOut(
        org_id=org.org_id,
        name=org.name,
        plan=org.plan,
        approval_cost_threshold=org.approval_cost_threshold,
        max_budget_overhead=org.max_budget_overhead,
        allow_safety_stock_breach=org.allow_safety_stock_breach,
    )


@router.get("/policy", response_model=OrgPolicyOut)
def get_policy(_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> OrgPolicyOut:
    return _out(load_org_policy(db))


@router.patch("/policy", response_model=OrgPolicyOut)
def patch_policy(
    payload: OrgPolicyUpdate,
    _admin: User = Depends(can_admin),
    db: Session = Depends(get_db),
) -> OrgPolicyOut:
    org = load_org_policy(db)
    if payload.name is not None:
        org.name = payload.name.strip() or org.name
    if payload.approval_cost_threshold is not None:
        org.approval_cost_threshold = payload.approval_cost_threshold
    if payload.max_budget_overhead is not None:
        org.max_budget_overhead = payload.max_budget_overhead
    if payload.allow_safety_stock_breach is not None:
        org.allow_safety_stock_breach = payload.allow_safety_stock_breach
    if org.max_budget_overhead < org.approval_cost_threshold:
        raise AppError("INVALID_POLICY", "Budget cap must be at least the approval threshold", 422)
    db.flush()
    return _out(org)
