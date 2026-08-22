"""Sandbox connectors. They mutate the local network, not a real carrier."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.execution import execute_inventory_transfer, execute_reroute
from app.models import Connector, Shipment
from app.models.enums import ConnectorStatus


def _pulse(session: Session, provider: str) -> None:
    connector = session.scalar(select(Connector).where(Connector.provider == provider))
    if connector is None:
        return
    connector.last_heartbeat = datetime.now(timezone.utc)
    if connector.status == ConnectorStatus.DISCONNECTED.value:
        connector.status = ConnectorStatus.SANDBOX.value


class SimulatedCarrierExecutor:
    def reroute(
        self,
        session: Session,
        *,
        shipment: Shipment,
        route_id: str,
        carrier_id: str,
        mode: str,
        duration_hours: float,
    ) -> Shipment:
        result = execute_reroute(
            session,
            shipment=shipment,
            route_id=route_id,
            carrier_id=carrier_id,
            mode=mode,
            duration_hours=duration_hours,
        )
        _pulse(session, "MAERSK" if mode != "AIR" else "FLEXPORT")
        return result


class SimulatedWarehouseExecutor:
    def transfer(
        self,
        session: Session,
        *,
        from_warehouse_id: str,
        to_warehouse_id: str,
        product_id: str,
        quantity: int,
    ) -> None:
        execute_inventory_transfer(
            session,
            from_warehouse_id=from_warehouse_id,
            to_warehouse_id=to_warehouse_id,
            product_id=product_id,
            quantity=quantity,
        )
        _pulse(session, "SAP_EWM")
