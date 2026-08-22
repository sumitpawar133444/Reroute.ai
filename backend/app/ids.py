"""Stable, demo-friendly identifier helpers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session


def next_id(session: Session, model, field: str, prefix: str, width: int = 4) -> str:
    values = session.scalars(select(getattr(model, field))).all()
    highest = 0
    needle = f"{prefix}-"
    for value in values:
        if not value or not value.startswith(needle):
            continue
        suffix = value[len(needle) :]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"{prefix}-{highest + 1:0{width}d}"
