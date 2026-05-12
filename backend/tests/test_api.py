"""End-to-end API tests for the AI-DLC backend."""
import pytest
import asyncio
import json
from fastapi.testclient import TestClient

# Force demo mode before importing app
import os
os.environ["AGENT_MODE"] = "demo"

from app.main import app, requirements, orchestrator


@pytest.fixture(autouse=True)
def clear_state():
    """Reset state between tests."""
    requirements.clear()
    orchestrator._pending_approvals.clear()
    yield
    requirements.clear()


client = TestClient(app)


# ── Basic API Tests ─────────────────────────────────────

def test_list_requirements_empty():
    resp = client.get("/api/requirements")
    assert resp.status_code == 200
    assert resp.json() == []


def test_create_requirement():
    resp = client.post("/api/requirements", json={
        "title": "Add login page",
        "description": "Users need to log in with email and password",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Add login page"
    assert data["stage"] == "requirements"
    assert data["approval_status"] == "pending"
    assert "id" in data


def test_create_and_list():
    client.post("/api/requirements", json={
        "title": "Feature A",
        "description": "Description A",
    })
    client.post("/api/requirements", json={
        "title": "Feature B",
        "description": "Description B",
    })
    resp = client.get("/api/requirements")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_get_requirement_by_id():
    resp = client.post("/api/requirements", json={
        "title": "Test",
        "description": "Test desc",
    })
    req_id = resp.json()["id"]
    resp2 = client.get(f"/api/requirements/{req_id}")
    assert resp2.status_code == 200
    assert resp2.json()["title"] == "Test"


def test_get_requirement_not_found():
    resp = client.get("/api/requirements/nonexistent")
    assert resp.status_code == 200
    assert resp.json() == {"error": "not found"}


def test_get_personas():
    resp = client.get("/api/personas")
    assert resp.status_code == 200
    data = resp.json()
    assert "requirements" in data
    assert "grooming" in data
    assert "development" in data
    assert data["requirements"]["name"] == "Sarah — Product Manager"
    assert data["requirements"]["avatar"] == "📋"


def test_start_pipeline_not_found():
    resp = client.post("/api/requirements/nonexistent/start")
    assert resp.status_code == 200
    assert resp.json() == {"error": "not found"}


def test_approve_not_found():
    resp = client.post("/api/approve", json={
        "requirement_id": "nonexistent",
        "stage": "requirements",
        "approved": True,
    })
    assert resp.status_code == 200
    assert resp.json() == {"error": "not found"}


def test_start_pipeline():
    resp = client.post("/api/requirements", json={
        "title": "Pipeline test",
        "description": "Testing pipeline start",
    })
    req_id = resp.json()["id"]
    resp2 = client.post(f"/api/requirements/{req_id}/start")
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "pipeline started"


# ── WebSocket Test ──────────────────────────────────────

def test_websocket_connect():
    with client.websocket_connect("/ws") as ws:
        # Connection should succeed
        # Create a requirement to trigger a broadcast
        client.post("/api/requirements", json={
            "title": "WS test",
            "description": "WebSocket test",
        })
        data = ws.receive_json()
        assert data["event_type"] == "created"
        assert "WS test" in data["message"]
