"""Tests for the AgentCore client demo mode."""
import pytest
import asyncio
import os

os.environ["AGENT_MODE"] = "demo"

from app.agentcore_client import AgentCoreClient


@pytest.fixture
def client():
    return AgentCoreClient()


def _run(coro):
    """Helper to run async in sync tests."""
    return asyncio.get_event_loop().run_until_complete(coro)


def test_demo_mode_default():
    c = AgentCoreClient()
    assert c.mode == "demo"


def test_demo_requirements(client):
    result = _run(client.invoke_agent("requirements", {
        "title": "Add search",
        "description": "Full-text search for products",
    }))
    assert "result" in result
    assert "agent_events" in result
    data = result["result"]
    assert "summary" in data
    assert "acceptance_criteria" in data
    assert isinstance(data["acceptance_criteria"], list)
    assert len(data["acceptance_criteria"]) > 0
    assert "risks" in data
    assert "priority" in data


def test_demo_grooming(client):
    result = _run(client.invoke_agent("grooming", {
        "requirements_output": '{"summary": "test"}',
    }))
    data = result["result"]
    assert "tasks" in data
    assert isinstance(data["tasks"], list)
    assert len(data["tasks"]) > 0
    assert "total_points" in data
    for task in data["tasks"]:
        assert "title" in task
        assert "points" in task


def test_demo_development(client):
    result = _run(client.invoke_agent("development", {
        "grooming_output": '{}',
        "requirement_id": "abc123",
    }))
    data = result["result"]
    assert "files" in data
    assert isinstance(data["files"], list)
    assert len(data["files"]) > 0
    for f in data["files"]:
        assert "path" in f
        assert "content" in f
        assert "language" in f
    assert "branch" in data


def test_demo_code_review(client):
    result = _run(client.invoke_agent("code_review", {
        "development_output": '{}',
        "requirement_id": "abc123",
    }))
    data = result["result"]
    assert "approved" in data
    assert "score" in data
    assert isinstance(data["score"], int)
    assert 1 <= data["score"] <= 10
    assert "issues" in data


def test_demo_qa(client):
    result = _run(client.invoke_agent("qa", {
        "development_output": '{}',
        "requirements_output": '{}',
    }))
    data = result["result"]
    assert "unit_tests" in data
    assert "functional_tests" in data
    assert "stress_tests" in data
    assert "coverage_estimate" in data
    assert isinstance(data["coverage_estimate"], int)


def test_demo_deployment(client):
    result = _run(client.invoke_agent("deployment", {
        "development_output": '{}',
        "requirement_id": "abc123",
    }))
    data = result["result"]
    assert "gitlab_ci" in data
    assert "dockerfile" in data
    assert "deploy_scripts" in data
    assert "rollback_plan" in data
    assert "environments" in data


def test_agent_events_structure(client):
    """Verify all demo responses include properly structured agent events."""
    for stage in ["requirements", "grooming", "development", "code_review", "qa", "deployment"]:
        result = _run(client.invoke_agent(stage, {
            "title": "Test", "description": "Test",
            "requirement_id": "t1",
            "requirements_output": "{}",
            "development_output": "{}",
            "grooming_output": "{}",
        }))
        events = result["agent_events"]
        assert isinstance(events, list)
        assert len(events) > 0
        for evt in events:
            assert "type" in evt
