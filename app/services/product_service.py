from sqlalchemy.orm import Session
from sqlalchemy import Select, Update
from decimal import Decimal

from app.db.models.product import Product
from app.schemas.product import ProductCreate, ProductUpdate
from app.api import deps

def create_product(db: Session, p: ProductCreate) -> Product:
    product = Product(
        sku = p.sku,
        name = p.name,
        description = p.description,
        price = Decimal(p.price),
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

def get_product(db: Session, product_id: int) -> Product | None:
    return db.query(Product).filter(Product.id == product_id, Product.is_active == True).first()

def get_product_by_sku(db: Session, sku: str) -> Product | None:
    return db.query(Product).filter(Product.sku == sku, Product.is_active == True).first()

def list_products(db: Session):
    return db.query(Product).filter(Product.is_active == True).all()

def update_product(db: Session, product: Product, updates: ProductUpdate) -> Product:
    data = updates.model_dump(exclude_unset=True)

    for k, v in data.items():
        setattr(product, k, v)
    
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

def delete_product(db: Session, product: Product):
    product.is_active = False
    db.add(product)
    db.commit()
    db.refresh(product)
    return product