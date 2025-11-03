from __future__ import annotations
from typing import Optional
from decimal import Decimal
from pydantic import BaseModel, Field
from datetime import datetime

class ProductBase(BaseModel):
    name: str = Field(..., max_length=120)
    description: Optional[str] = None
    price: Decimal = Field(..., description="Price of the product")


class ProductCreate(ProductBase):
    sku: Optional[str] = None

class ProductUpdate(ProductBase):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[str] = None
    is_active: Optional[bool] = None

class ProductResponse(ProductBase):
    id: int
    sku: Optional[str]
    is_active: bool
    name: str
    description: Optional[str]
    price: Decimal
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}



