"""Dashboard API — aggregate stats."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from ..database import get_db
from ..models import Product, Customer, Order, OrderStatus
from ..schemas import DashboardStats

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/", response_model=DashboardStats)
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    products = (await db.execute(select(func.count(Product.id)))).scalar() or 0
    customers = (await db.execute(select(func.count(Customer.id)))).scalar() or 0
    orders = (await db.execute(select(func.count(Order.id)))).scalar() or 0
    revenue = (await db.execute(select(func.sum(Order.total)))).scalar() or 0.0
    pending = (await db.execute(
        select(func.count(Order.id)).where(Order.status == OrderStatus.PENDING)
    )).scalar() or 0
    cats = (await db.execute(select(Product.category).distinct())).scalars().all()
    return DashboardStats(
        total_products=products,
        total_customers=customers,
        total_orders=orders,
        revenue=round(revenue, 2),
        pending_orders=pending,
        categories=list(cats),
    )
