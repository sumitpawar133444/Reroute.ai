from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.errors import AppError
from app.models import (
    Customer,
    Decision,
    Inventory,
    Order,
    Product,
    Route,
    Shipment,
    User,
    Warehouse,
)
from app.schemas import (
    CustomerSchema,
    DecisionSchema,
    InventorySchema,
    OrderSchema,
    ProductSchema,
    RouteSchema,
    ShipmentSchema,
    WarehouseSchema,
)

router = APIRouter(
    prefix="/api", tags=["network"], dependencies=[Depends(get_current_user)]
)


@router.get("/warehouses", response_model=list[WarehouseSchema])
def list_warehouses(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[WarehouseSchema]:
    rows = list(
        db.scalars(
            select(Warehouse)
            .where(Warehouse.org_id == user.org_id)
            .order_by(Warehouse.warehouse_id)
        )
    )
    return [WarehouseSchema.model_validate(row) for row in rows]


@router.get("/customers", response_model=list[CustomerSchema])
def list_customers(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[CustomerSchema]:
    rows = list(
        db.scalars(
            select(Customer)
            .where(Customer.org_id == user.org_id)
            .order_by(Customer.customer_id)
        )
    )
    return [CustomerSchema.model_validate(row) for row in rows]


@router.get("/products", response_model=list[ProductSchema])
def list_products(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ProductSchema]:
    rows = list(
        db.scalars(
            select(Product)
            .where(Product.org_id == user.org_id)
            .order_by(Product.product_id)
        )
    )
    return [ProductSchema.model_validate(row) for row in rows]


@router.get("/shipments", response_model=list[ShipmentSchema])
def list_shipments(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ShipmentSchema]:
    rows = list(
        db.scalars(
            select(Shipment)
            .where(Shipment.org_id == user.org_id)
            .order_by(Shipment.shipment_id)
        )
    )
    return [ShipmentSchema.model_validate(row) for row in rows]


@router.get("/shipments/{shipment_id}", response_model=ShipmentSchema)
def get_shipment(
    shipment_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShipmentSchema:
    row = db.scalar(
        select(Shipment).where(
            Shipment.shipment_id == shipment_id, Shipment.org_id == user.org_id
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", f"Shipment {shipment_id} not found", 404)
    return ShipmentSchema.model_validate(row)


@router.get("/orders", response_model=list[OrderSchema])
def list_orders(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[OrderSchema]:
    rows = list(
        db.scalars(
            select(Order).where(Order.org_id == user.org_id).order_by(Order.order_id)
        )
    )
    return [OrderSchema.model_validate(row) for row in rows]


@router.get("/inventory", response_model=list[InventorySchema])
def list_inventory(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[InventorySchema]:
    rows = list(
        db.scalars(
            select(Inventory)
            .where(Inventory.org_id == user.org_id)
            .order_by(Inventory.inventory_id)
        )
    )
    return [InventorySchema.model_validate(row) for row in rows]


@router.get("/routes", response_model=list[RouteSchema])
def list_routes(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[RouteSchema]:
    rows = list(
        db.scalars(
            select(Route).where(Route.org_id == user.org_id).order_by(Route.route_id)
        )
    )
    return [RouteSchema.model_validate(row) for row in rows]


@router.get("/decisions", response_model=list[DecisionSchema])
def list_decisions(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[DecisionSchema]:
    rows = list(
        db.scalars(
            select(Decision)
            .where(Decision.org_id == user.org_id)
            .order_by(Decision.created_at.desc())
        )
    )
    return [DecisionSchema.model_validate(row) for row in rows]


@router.get("/decisions/{decision_id}", response_model=DecisionSchema)
def get_decision(
    decision_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DecisionSchema:
    row = db.scalar(
        select(Decision).where(
            Decision.decision_id == decision_id, Decision.org_id == user.org_id
        )
    )
    if row is None:
        raise AppError("NOT_FOUND", f"Decision {decision_id} not found", 404)
    return DecisionSchema.model_validate(row)
