from fastapi import APIRouter, Depends, Query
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

MAX_LIMIT = 100
DEFAULT_LIMIT = 25


def _apply_pagination(query, limit: int, offset: int):
    return query.limit(min(limit, MAX_LIMIT)).offset(offset)


def _apply_sort(query, model, sort_by: str, sort_desc: bool):
    if not sort_by:
        return query
    col = getattr(model, sort_by, None)
    if col is not None:
        query = query.order_by(col.desc() if sort_desc else col.asc())
    return query


@router.get("/warehouses", response_model=list[WarehouseSchema])
def list_warehouses(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("warehouse_id"),
    sort_desc: bool = Query(False),
) -> list[WarehouseSchema]:
    query = select(Warehouse).where(Warehouse.org_id == user.org_id)
    query = _apply_sort(query, Warehouse, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [WarehouseSchema.model_validate(row) for row in rows]


@router.get("/customers", response_model=list[CustomerSchema])
def list_customers(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("customer_id"),
    sort_desc: bool = Query(False),
    priority: str | None = Query(None),
) -> list[CustomerSchema]:
    query = select(Customer).where(Customer.org_id == user.org_id)
    if priority:
        query = query.where(Customer.priority == priority)
    query = _apply_sort(query, Customer, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [CustomerSchema.model_validate(row) for row in rows]


@router.get("/products", response_model=list[ProductSchema])
def list_products(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("product_id"),
    sort_desc: bool = Query(False),
    category: str | None = Query(None),
) -> list[ProductSchema]:
    query = select(Product).where(Product.org_id == user.org_id)
    if category:
        query = query.where(Product.category == category)
    query = _apply_sort(query, Product, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [ProductSchema.model_validate(row) for row in rows]


@router.get("/shipments", response_model=list[ShipmentSchema])
def list_shipments(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("expected_arrival_time"),
    sort_desc: bool = Query(False),
    status: str | None = Query(None),
    origin: str | None = Query(None),
    destination: str | None = Query(None),
) -> list[ShipmentSchema]:
    query = select(Shipment).where(Shipment.org_id == user.org_id)
    if status:
        query = query.where(Shipment.status == status)
    if origin:
        query = query.where(Shipment.origin == origin)
    if destination:
        query = query.where(Shipment.destination == destination)
    query = _apply_sort(query, Shipment, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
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
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("order_value"),
    sort_desc: bool = Query(True),
    status: str | None = Query(None),
    priority: str | None = Query(None),
) -> list[OrderSchema]:
    query = select(Order).where(Order.org_id == user.org_id)
    if status:
        query = query.where(Order.status == status)
    if priority:
        query = query.where(Order.priority == priority)
    query = _apply_sort(query, Order, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [OrderSchema.model_validate(row) for row in rows]


@router.get("/inventory", response_model=list[InventorySchema])
def list_inventory(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("inventory_id"),
    sort_desc: bool = Query(False),
    warehouse_id: str | None = Query(None),
    product_id: str | None = Query(None),
) -> list[InventorySchema]:
    query = select(Inventory).where(Inventory.org_id == user.org_id)
    if warehouse_id:
        query = query.where(Inventory.warehouse_id == warehouse_id)
    if product_id:
        query = query.where(Inventory.product_id == product_id)
    query = _apply_sort(query, Inventory, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [InventorySchema.model_validate(row) for row in rows]


@router.get("/routes", response_model=list[RouteSchema])
def list_routes(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("route_id"),
    sort_desc: bool = Query(False),
    origin: str | None = Query(None),
    destination: str | None = Query(None),
) -> list[RouteSchema]:
    query = select(Route).where(Route.org_id == user.org_id)
    if origin:
        query = query.where(Route.origin == origin)
    if destination:
        query = query.where(Route.destination == destination)
    query = _apply_sort(query, Route, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
    return [RouteSchema.model_validate(row) for row in rows]


@router.get("/decisions", response_model=list[DecisionSchema])
def list_decisions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("created_at"),
    sort_desc: bool = Query(True),
    incident_id: str | None = Query(None),
) -> list[DecisionSchema]:
    query = select(Decision).where(Decision.org_id == user.org_id)
    if incident_id:
        query = query.where(Decision.incident_id == incident_id)
    query = _apply_sort(query, Decision, sort_by, sort_desc)
    query = _apply_pagination(query, limit, offset)
    rows = list(db.scalars(query))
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
