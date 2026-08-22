from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models import Connector, Inventory, Route, Shipment, User, Warehouse
from app.models.enums import ConnectorStatus, ShipmentStatus

router = APIRouter(prefix="/api/network", tags=["network"])

DELAYED = {ShipmentStatus.DELAYED.value, ShipmentStatus.BLOCKED.value}


class NetworkNodeOut(BaseModel):
    node_id: str
    name: str
    kind: str
    location: str
    country: str
    shipments: int
    delayed: int
    inventory_skus: int


class NetworkSnapshot(BaseModel):
    nodes: list[NetworkNodeOut]
    routes: int
    in_transit: int
    delayed: int
    connectors_sandbox: int


@router.get("", response_model=NetworkSnapshot)
def network_snapshot(
    _user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> NetworkSnapshot:
    warehouses = list(
        db.scalars(
            select(Warehouse)
            .where(Warehouse.org_id == _user.org_id)
            .order_by(Warehouse.warehouse_id)
        )
    )
    shipments = list(
        db.scalars(select(Shipment).where(Shipment.org_id == _user.org_id))
    )
    inventory = list(
        db.scalars(select(Inventory).where(Inventory.org_id == _user.org_id))
    )
    nodes: list[NetworkNodeOut] = []
    for warehouse in warehouses:
        here = [
            row
            for row in shipments
            if row.current_node == warehouse.location
            or row.origin == warehouse.location
        ]
        nodes.append(
            NetworkNodeOut(
                node_id=warehouse.warehouse_id,
                name=warehouse.name,
                kind="warehouse",
                location=warehouse.location,
                country=warehouse.country,
                shipments=len(here),
                delayed=sum(1 for row in here if row.status in DELAYED),
                inventory_skus=sum(
                    1 for row in inventory if row.warehouse_id == warehouse.warehouse_id
                ),
            )
        )
    route_count = (
        db.scalar(
            select(func.count()).select_from(Route).where(Route.org_id == _user.org_id)
        )
        or 0
    )
    in_transit = sum(
        1 for row in shipments if row.status == ShipmentStatus.IN_TRANSIT.value
    )
    delayed = sum(1 for row in shipments if row.status in DELAYED)
    connectors = list(
        db.scalars(select(Connector).where(Connector.org_id == _user.org_id))
    )
    sandbox = sum(
        1
        for row in connectors
        if row.status
        in {ConnectorStatus.SANDBOX.value, ConnectorStatus.CONNECTED.value}
    )
    return NetworkSnapshot(
        nodes=nodes,
        routes=int(route_count),
        in_transit=in_transit,
        delayed=delayed,
        connectors_sandbox=sandbox,
    )
