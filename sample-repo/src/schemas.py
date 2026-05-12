"""Pydantic schemas for request/response validation."""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ProductCreate(BaseModel):
    name: str
    description: str = ""
    price: float
    stock: int = 0
    category: str = "general"
    image_url: str = ""


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    category: Optional[str] = None


class ProductResponse(BaseModel):
    id: str
    name: str
    description: str
    price: float
    stock: int
    category: str
    image_url: str
    created_at: datetime
    class Config:
        from_attributes = True


class CustomerCreate(BaseModel):
    email: str
    name: str
    phone: str = ""
    address: str = ""
    city: str = ""
    state: str = ""
    zip_code: str = ""


class CustomerResponse(BaseModel):
    id: str
    email: str
    name: str
    phone: str
    address: str
    city: str
    state: str
    zip_code: str
    created_at: datetime
    class Config:
        from_attributes = True


class OrderItemCreate(BaseModel):
    product_id: str
    quantity: int


class OrderItemResponse(BaseModel):
    id: str
    product_id: str
    product_name: str = ""
    quantity: int
    unit_price: float
    subtotal: float
    class Config:
        from_attributes = True


class OrderCreate(BaseModel):
    customer_id: str
    items: list[OrderItemCreate]
    shipping_address: str = ""
    notes: str = ""


class OrderResponse(BaseModel):
    id: str
    customer_id: str
    customer_name: str = ""
    status: str
    total: float
    shipping_address: str
    notes: str
    items: list[OrderItemResponse] = []
    created_at: datetime
    updated_at: datetime
    class Config:
        from_attributes = True


class OrderStatusUpdate(BaseModel):
    status: str


class DashboardStats(BaseModel):
    total_products: int
    total_customers: int
    total_orders: int
    revenue: float
    pending_orders: int
    categories: list[str]
