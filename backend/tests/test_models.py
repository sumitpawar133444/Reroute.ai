from sqlalchemy import select

from app.models import Customer, Product
from app.models.enums import Priority
from app.schemas import CustomerSchema, ProductSchema
from app.seed import seed_database


def test_customer_schema_round_trip(session):
    seed_database(session)
    customer = session.scalar(select(Customer).where(Customer.customer_id == "CUS-001"))
    assert customer is not None
    parsed = CustomerSchema.model_validate(customer)
    assert parsed.name == "Apex Pharma"
    assert parsed.priority == Priority.CRITICAL


def test_product_hazmat_schema_round_trip(session):
    seed_database(session)
    product = session.scalar(select(Product).where(Product.product_id == "PRD-004"))
    parsed = ProductSchema.model_validate(product)
    assert parsed.hazmat is True
    assert parsed.air_forbidden is True
    assert parsed.hazmat_class == "UN3480"
