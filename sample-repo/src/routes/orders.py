"""Order API routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..models import Order, OrderItem, Product, Customer, OrderStatus
from ..schemas import OrderCreate, OrderResponse, OrderItemResponse, OrderStatusUpdate

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get("/", response_model=list[OrderResponse])
async def list_orders(
    status: str = None,
    customer_id: str = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Order).options(
        selectinload(Order.items).selectinload(OrderItem.product),
        selectinload(Order.customer),
    ).order_by(Order.created_at.desc())
    if status:
        query = query.where(Order.status == status)
    if customer_id:
        query = query.where(Order.customer_id == customer_id)
    result = await db.execute(query)
    orders = result.scalars().all()
    return [_format_order(o) for o in orders]


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Order).where(Order.id == order_id)
        .options(
            selectinload(Order.items).selectinload(OrderItem.product),
            selectinload(Order.customer),
        )
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _format_order(order)


@router.post("/", response_model=OrderResponse)
async def create_order(body: OrderCreate, db: AsyncSession = Depends(get_db)):
    """Create a new order with items. Validates stock and calculates totals."""
    # Validate customer
    cust = await db.execute(select(Customer).where(Customer.id == body.customer_id))
    customer = cust.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Build order items, validate products and stock
    order_items = []
    total = 0.0
    for item in body.items:
        prod_result = await db.execute(select(Product).where(Product.id == item.product_id))
        product = prod_result.scalar_one_or_none()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        if product.stock < item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for {product.name}: {product.stock} available, {item.quantity} requested",
            )
        subtotal = product.price * item.quantity
        total += subtotal
        order_items.append(OrderItem(
            product_id=product.id,
            quantity=item.quantity,
            unit_price=product.price,
            subtotal=subtotal,
        ))
        # Deduct stock
        product.stock -= item.quantity

    order = Order(
        customer_id=body.customer_id,
        total=round(total, 2),
        shipping_address=body.shipping_address or customer.address,
        notes=body.notes,
        items=order_items,
    )
    db.add(order)
    await db.commit()

    # Reload with relationships
    result = await db.execute(
        select(Order).where(Order.id == order.id)
        .options(
            selectinload(Order.items).selectinload(OrderItem.product),
            selectinload(Order.customer),
        )
    )
    return _format_order(result.scalar_one())


@router.patch("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(order_id: str, body: OrderStatusUpdate, db: AsyncSession = Depends(get_db)):
    """Update order status."""
    result = await db.execute(
        select(Order).where(Order.id == order_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product), selectinload(Order.customer))
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    try:
        order.status = OrderStatus(body.status)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {body.status}")
    await db.commit()
    await db.refresh(order)
    return _format_order(order)


def _format_order(order: Order) -> dict:
    """Format order with nested relationships for response."""
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "customer_name": order.customer.name if order.customer else "",
        "status": order.status.value if isinstance(order.status, OrderStatus) else order.status,
        "total": order.total,
        "shipping_address": order.shipping_address,
        "notes": order.notes,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product.name if item.product else "",
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.subtotal,
            }
            for item in order.items
        ],
        "created_at": order.created_at,
        "updated_at": order.updated_at,
    }
