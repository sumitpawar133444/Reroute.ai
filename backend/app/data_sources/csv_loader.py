"""CSV ingest stub.

Drop partner extracts into `backend/data/ingest/` with these files:

    customers.csv
    products.csv
    warehouses.csv
    inventory.csv
    carriers.csv
    routes.csv
    orders.csv
    shipments.csv

Column names should match the SQLAlchemy field names. The optimizer, HITL gate,
and frontend do not change when a real extract replaces the synthetic catalog.
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType

from app.config import BACKEND_ROOT
from app.errors import AppError

INGEST_DIR = BACKEND_ROOT / "data" / "ingest"
REQUIRED = (
    "customers.csv",
    "products.csv",
    "warehouses.csv",
    "inventory.csv",
    "carriers.csv",
    "routes.csv",
    "orders.csv",
    "shipments.csv",
)


def load_catalog() -> ModuleType:
    missing = [name for name in REQUIRED if not (INGEST_DIR / name).exists()]
    raise AppError(
        "CSV_INGEST",
        "Partner CSV ingest is not wired for the hackathon. "
        f"Expected files in {INGEST_DIR}: {', '.join(REQUIRED)}. "
        f"Missing: {', '.join(missing) or 'none'}. Keep DATA_SOURCE=synthetic.",
        501,
    )
