"""Tests for the Product Ordering System."""
import pytest
from httpx import AsyncClient, ASGITransport
from src.app import app
from src.database import init_db, engine, Base


@pytest.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_create_and_list_products(client):
    resp = await client.post("/api/products/", json={
        "name": "Test Widget", "price": 9.99, "stock": 100, "category": "Test",
    })
    assert resp.status_code == 200
    pid = resp.json()["id"]

    resp = await client.get("/api/products/")
    assert any(p["id"] == pid for p in resp.json())


@pytest.mark.asyncio
async def test_create_customer_and_order(client):
    # Create product
    prod = await client.post("/api/products/", json={
        "name": "Order Test Item", "price": 25.00, "stock": 10,
    })
    pid = prod.json()["id"]

    # Create customer
    cust = await client.post("/api/customers/", json={
        "email": "test@test.com", "name": "Test User",
    })
    cid = cust.json()["id"]

    # Create order
    order = await client.post("/api/orders/", json={
        "customer_id": cid,
        "items": [{"product_id": pid, "quantity": 2}],
    })
    assert order.status_code == 200
    data = order.json()
    assert data["total"] == 50.00
    assert len(data["items"]) == 1
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_insufficient_stock(client):
    prod = await client.post("/api/products/", json={
        "name": "Scarce Item", "price": 10.00, "stock": 1,
    })
    cust = await client.post("/api/customers/", json={
        "email": "stock@test.com", "name": "Stock Tester",
    })
    order = await client.post("/api/orders/", json={
        "customer_id": cust.json()["id"],
        "items": [{"product_id": prod.json()["id"], "quantity": 5}],
    })
    assert order.status_code == 400
    assert "Insufficient stock" in order.json()["detail"]
