"""Stable interfaces for carriers, WMS, and event feeds.

Live Maersk / SAP / AIS clients implement these protocols. The demo uses
`simulated.py`. Decision math never lives in a connector — connectors only
move state.
"""

from __future__ import annotations

from typing import Protocol

from sqlalchemy.orm import Session

from app.models import Shipment


class CarrierExecutor(Protocol):
    def reroute(
        self,
        session: Session,
        *,
        shipment: Shipment,
        route_id: str,
        carrier_id: str,
        mode: str,
        duration_hours: float,
    ) -> Shipment: ...


class WarehouseExecutor(Protocol):
    def transfer(
        self,
        session: Session,
        *,
        from_warehouse_id: str,
        to_warehouse_id: str,
        product_id: str,
        quantity: int,
    ) -> None: ...
