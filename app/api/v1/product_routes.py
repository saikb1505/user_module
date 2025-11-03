from typing import List
from fastapi import APIRouter, status, Depends, HTTPException
from app.schemas.product import ProductCreate, ProductResponse, ProductUpdate
from app.services import product_service
from sqlalchemy.orm import Session
from app.db import session as db_session

router = APIRouter(prefix="/products", tags=["Products"])

@router.post('/', response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    item: ProductCreate,
    db: Session = Depends(db_session.get_db),
    
):
    if item.sku and product_service.get_product_by_sku(db, item.sku):
        raise HTTPException(status_code=400, detail="SKU already exists")
    product = product_service.create_product(db, item)
    return product

@router.get('/', response_model=List[ProductResponse])
def list_products(db: Session = Depends(db_session.get_db)):
    products = product_service.list_products(db)
    return products

@router.get("/{pid}", response_model=ProductResponse)
def get_product_by_id(pid: str, db: Session = Depends(db_session.get_db)):
    if pid.isdigit():
        product = product_service.get_product(db, pid)
    else:
        product = product_service.get_product_by_sku(db, pid)

    if not product:
        raise HTTPException(status_code=401, detail="Product not found")
    return product

# @router.get("/{sku}", response_model=ProductResponse)
# def get_product_by_sku(sku: str, db: Session = Depends(db_session.get_db)):
#     product = product_service.get_product_by_sku(db, sku)
#     if not product:
#         raise HTTPException(status_code=401, detail="Product not found")
#     return product

# get product by ID
# get product by SKU
# push everything to github