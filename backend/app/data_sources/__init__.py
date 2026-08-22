"""Replaceable network catalog. Agents and the UI never import CSV/API loaders directly."""

from __future__ import annotations

from types import ModuleType

from app.config import settings
from app.errors import AppError


def load_network_catalog() -> ModuleType:
    """Return a module with CUSTOMERS, PRODUCTS, WAREHOUSES, ROUTES, DEMO_IN_TRANSIT, etc."""
    source = settings.data_source.strip().lower()
    if source in {"synthetic", "seed", "db"}:
        from app import seed_catalog

        return seed_catalog
    if source == "csv":
        from app.data_sources.csv_loader import load_catalog

        return load_catalog()
    if source in {"api", "rest"}:
        raise AppError(
            "DATA_SOURCE",
            "REST catalog ingest is stubbed. Point DATA_SOURCE=synthetic until a design partner API exists.",
            501,
        )
    if source in {"stream", "event"}:
        raise AppError(
            "DATA_SOURCE",
            "Event-stream ingest is stubbed. The control tower reads the operational database after ingest.",
            501,
        )
    raise AppError("DATA_SOURCE", f"Unknown DATA_SOURCE '{source}'", 400)
