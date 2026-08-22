from collections.abc import Callable, Generator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.errors import AppError
from app.identity import ensure_identity, get_demo_user
from app.models import User
from app.models.enums import UserRole
from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_current_user(
    db: Session = Depends(get_db),
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    ensure_identity(db)
    if creds is None:
        if settings.auth_required:
            raise AppError("UNAUTHORIZED", "Sign in required", 401)
        return get_demo_user(db)
    try:
        payload = decode_access_token(creds.credentials)
    except InvalidTokenError as exc:
        raise AppError("UNAUTHORIZED", "Invalid or expired session", 401) from exc
    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise AppError("UNAUTHORIZED", "Account is not active", 401)
    return user


def require_authenticated_user(
    db: Session = Depends(get_db),
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    """Require a bearer token even when local demo auth is enabled."""
    if creds is None:
        raise AppError("UNAUTHORIZED", "Sign in required", 401)
    return get_current_user(db=db, creds=creds)


def require_roles(*roles: UserRole) -> Callable[..., User]:
    allowed = {role.value for role in roles}

    def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise AppError(
                "FORBIDDEN",
                f"Role {user.role} cannot perform this action",
                403,
            )
        return user

    return _check


can_operate = require_roles(UserRole.ADMIN, UserRole.COORDINATOR, UserRole.ANALYST)
can_approve = require_roles(UserRole.ADMIN, UserRole.COORDINATOR)
can_admin = require_roles(UserRole.ADMIN)
