"""SQLAlchemy engine, session, and schema bootstrap."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.models.base import Base

_url = settings.resolved_database_url
_engine_kwargs: dict = {"echo": False, "future": True, "pool_pre_ping": True}
if _url.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
    if ":memory:" in _url:
        _engine_kwargs["poolclass"] = StaticPool
else:
    _engine_kwargs["pool_size"] = 5
    _engine_kwargs["max_overflow"] = 10
    _engine_kwargs["connect_args"] = {"connect_timeout": 10}

engine = create_engine(_url, **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:  # noqa: ANN001
    if settings.resolved_database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


def init_db() -> None:
    from app import models  # noqa: F401 — register mappers
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    if "incidents" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("incidents")}
        if "impact_snapshot" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE incidents ADD COLUMN impact_snapshot JSON"))
    _widen_status_columns()
    Base.metadata.create_all(bind=engine)


def _widen_status_columns() -> None:
    """SQLite ignores VARCHAR length; Postgres does not. AWAITING_APPROVAL is 18 chars."""
    if engine.dialect.name != "postgresql":
        return
    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    targets = (
        ("incidents", "status"),
        ("disruption_events", "status"),
        ("orders", "status"),
        ("shipments", "status"),
        ("carriers", "status"),
        ("decisions", "approval_status"),
        ("decisions", "execution_status"),
        ("approvals", "status"),
        ("inventory_transfers", "status"),
        ("audit_events", "status"),
    )
    with engine.begin() as connection:
        for table, column in targets:
            if table not in inspector.get_table_names():
                continue
            meta = {row["name"]: row for row in inspector.get_columns(table)}
            col = meta.get(column)
            if col is None:
                continue
            length = getattr(col.get("type"), "length", None)
            if length is not None and length < 32:
                connection.execute(text(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE VARCHAR(32)"))



def get_db() -> Generator[Session, None, None]:
    yield from get_session()


def get_session() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
