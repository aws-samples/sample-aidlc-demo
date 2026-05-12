"""Integration test: full pipeline flow with demo agents."""
import pytest
import asyncio
import os

os.environ["AGENT_MODE"] = "demo"

from app.models import Requirement, Stage, AgentEvent
from app.agent import AgentOrchestrator


@pytest.fixture
def orchestrator():
    return AgentOrchestrator()


def test_full_pipeline_with_auto_approve():
    """Run the entire pipeline, auto-approving each stage."""
    orch = AgentOrchestrator()
    req = Requirement(title="Test feature", description="A test feature for pipeline testing")

    events_received = []

    async def mock_broadcast(event: AgentEvent):
        events_received.append(event)

    async def run():
        # Start pipeline in background
        pipeline_task = asyncio.create_task(orch.run_pipeline(req, mock_broadcast))

        # Auto-approve each stage as it comes
        stages_approved = set()
        for _ in range(600):  # timeout after 60s
            await asyncio.sleep(0.1)

            # Check if pipeline is done
            if pipeline_task.done():
                break

            # Find pending approvals and approve them
            for evt in events_received:
                if (evt.event_type == "approval_needed"
                        and evt.stage.value not in stages_approved):
                    stages_approved.add(evt.stage.value)
                    orch.resolve_approval(req.id, True, "Auto-approved by test")
                    break

        # Wait for pipeline to finish
        await asyncio.wait_for(pipeline_task, timeout=10)
        return events_received

    loop = asyncio.new_event_loop()
    try:
        events = loop.run_until_complete(run())
    finally:
        loop.close()

    # Verify we got events for all stages
    stages_seen = set()
    event_types_seen = set()
    for evt in events:
        stages_seen.add(evt.stage.value)
        event_types_seen.add(evt.event_type)

    # All 6 stages + done should appear
    assert "requirements" in stages_seen
    assert "grooming" in stages_seen
    assert "development" in stages_seen
    assert "code_review" in stages_seen
    assert "qa" in stages_seen
    assert "deployment" in stages_seen
    assert "done" in stages_seen

    # Key event types should appear
    assert "agent_message" in event_types_seen
    assert "started" in event_types_seen
    assert "thinking" in event_types_seen
    assert "tool_call" in event_types_seen
    assert "tool_result" in event_types_seen
    assert "approval_needed" in event_types_seen
    assert "completed" in event_types_seen

    # Requirement should be in done state
    assert req.stage == Stage.DONE

    # AI output should have data for all stages
    assert "requirements" in req.ai_output
    assert "grooming" in req.ai_output
    assert "development" in req.ai_output
    assert "code_review" in req.ai_output
    assert "qa" in req.ai_output
    assert "deployment" in req.ai_output

    # Verify output structure
    assert "acceptance_criteria" in req.ai_output["requirements"]
    assert "tasks" in req.ai_output["grooming"]
    assert "files" in req.ai_output["development"]
    assert "score" in req.ai_output["code_review"]
    assert "unit_tests" in req.ai_output["qa"]
    assert "gitlab_ci" in req.ai_output["deployment"]


def test_pipeline_rejection():
    """Verify pipeline stops when a stage is rejected."""
    orch = AgentOrchestrator()
    req = Requirement(title="Reject test", description="Should stop at grooming")

    events_received = []

    async def mock_broadcast(event: AgentEvent):
        events_received.append(event)

    async def run():
        pipeline_task = asyncio.create_task(orch.run_pipeline(req, mock_broadcast))

        approved_requirements = False
        for _ in range(300):
            await asyncio.sleep(0.1)
            if pipeline_task.done():
                break

            for evt in events_received:
                if evt.event_type == "approval_needed":
                    if evt.stage == Stage.REQUIREMENTS and not approved_requirements:
                        approved_requirements = True
                        orch.resolve_approval(req.id, True, "OK")
                    elif evt.stage == Stage.GROOMING:
                        orch.resolve_approval(req.id, False, "Not good enough")
                        break

        await asyncio.wait_for(pipeline_task, timeout=10)

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(run())
    finally:
        loop.close()

    # Should have stopped at grooming — no development output
    assert "requirements" in req.ai_output
    assert "grooming" in req.ai_output
    assert "development" not in req.ai_output

    # Check rejection event was broadcast
    rejection_events = [e for e in events_received if e.event_type == "rejected"]
    assert len(rejection_events) > 0
