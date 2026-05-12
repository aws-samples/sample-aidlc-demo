"""Stress tests for the AI-DLC backend."""
import pytest
import asyncio
import os
import time
import concurrent.futures

os.environ["AGENT_MODE"] = "demo"

from fastapi.testclient import TestClient
from app.main import app, requirements


@pytest.fixture(autouse=True)
def clear_state():
    requirements.clear()
    yield
    requirements.clear()


client = TestClient(app)


def test_concurrent_requirement_creation():
    """Create 50 requirements concurrently."""
    results = []

    def create_one(i):
        resp = client.post("/api/requirements", json={
            "title": f"Concurrent feature {i}",
            "description": f"Description for feature {i}",
        })
        return resp.status_code, resp.json()

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(create_one, i) for i in range(50)]
        for f in concurrent.futures.as_completed(futures):
            status, data = f.result()
            results.append((status, data))

    # All should succeed
    assert all(s == 200 for s, _ in results)

    # All should have unique IDs
    ids = [d["id"] for _, d in results]
    assert len(set(ids)) == 50

    # List should return all 50
    resp = client.get("/api/requirements")
    assert len(resp.json()) == 50


def test_rapid_list_requests():
    """Hit the list endpoint 100 times rapidly."""
    # Seed some data
    for i in range(10):
        client.post("/api/requirements", json={
            "title": f"Item {i}",
            "description": f"Desc {i}",
        })

    start = time.time()
    results = []

    def list_once():
        resp = client.get("/api/requirements")
        return resp.status_code, len(resp.json())

    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        futures = [executor.submit(list_once) for _ in range(100)]
        for f in concurrent.futures.as_completed(futures):
            results.append(f.result())

    elapsed = time.time() - start

    # All should succeed
    assert all(s == 200 for s, _ in results)
    # All should return 10 items
    assert all(c == 10 for _, c in results)
    # Should complete in reasonable time (< 10s)
    assert elapsed < 10, f"100 requests took {elapsed:.1f}s"


def test_concurrent_pipeline_starts():
    """Start 10 pipelines concurrently."""
    req_ids = []
    for i in range(10):
        resp = client.post("/api/requirements", json={
            "title": f"Pipeline {i}",
            "description": f"Pipeline test {i}",
        })
        req_ids.append(resp.json()["id"])

    results = []

    def start_one(req_id):
        resp = client.post(f"/api/requirements/{req_id}/start")
        return resp.status_code, resp.json()

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(start_one, rid) for rid in req_ids]
        for f in concurrent.futures.as_completed(futures):
            results.append(f.result())

    # All should succeed
    assert all(s == 200 for s, _ in results)
    assert all(d["status"] == "pipeline started" for _, d in results)


def test_websocket_multiple_connections():
    """Open 5 WebSocket connections simultaneously."""
    connections = []
    try:
        for _ in range(5):
            ws = client.websocket_connect("/ws")
            ws.__enter__()
            connections.append(ws)

        # Create a requirement — all connections should receive the event
        client.post("/api/requirements", json={
            "title": "Multi-WS test",
            "description": "Testing multiple WebSocket connections",
        })

        for ws in connections:
            data = ws.receive_json()
            assert data["event_type"] == "created"
    finally:
        for ws in connections:
            try:
                ws.__exit__(None, None, None)
            except Exception:
                pass
