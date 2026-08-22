from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.identity import ensure_identity
from app.models import Organization, User
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    user_id: str
    email: str
    name: str
    role: str
    org_id: str
    org_name: str
    plan: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _user_out(user: User, org: Organization) -> UserOut:
    return UserOut(
        user_id=user.user_id,
        email=user.email,
        name=user.name,
        role=user.role,
        org_id=org.org_id,
        org_name=org.name,
        plan=org.plan,
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    ensure_identity(db)
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise AppError("UNAUTHORIZED", "Invalid email or password", 401)
    org = db.get(Organization, user.org_id)
    if org is None:
        raise AppError("NOT_FOUND", "Organization missing", 404)
    token = create_access_token(user_id=user.user_id, email=user.email, role=user.role, org_id=user.org_id)
    return LoginResponse(access_token=token, user=_user_out(user, org))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    org = db.get(Organization, user.org_id)
    if org is None:
        raise AppError("NOT_FOUND", "Organization missing", 404)
    return _user_out(user, org)
