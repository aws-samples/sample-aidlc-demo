"""Agent Orchestrator — drives the SDLC pipeline via AgentCore agents + Memory.

Context flow is now memory-driven:
  1. Orchestrator sends a lightweight payload (requirement_id, title, stage)
  2. Agent reads prior stage outputs from AgentCore Memory
  3. Agent does its work
  4. Orchestrator writes the result back to Memory
  5. Next agent repeats from step 2

No more bloated payloads — agents collaborate through shared memory.
"""
from __future__ import annotations
import asyncio
import json
from typing import Callable, Optional
from .models import (
    Requirement, Stage, ApprovalStatus, AgentEvent, AGENT_PERSONAS,
)
from .agentcore_client import AgentCoreClient, AGENT_ARNS
from .pipeline_memory import PipelineMemory


def _persona(stage: Stage) -> dict:
    return AGENT_PERSONAS.get(stage, {"name": "AI Agent", "avatar": "🤖"})


def _evt(req_id: str, stage: Stage, event_type: str, message: str, **kw) -> AgentEvent:
    p = _persona(stage)
    arn = AGENT_ARNS.get(stage.value, "")
    return AgentEvent(
        requirement_id=req_id, stage=stage, event_type=event_type,
        message=message, agent_name=p["name"], agent_avatar=p["avatar"],
        agent_arn=arn, **kw,
    )


class AgentOrchestrator:
    def __init__(self):
        self.agentcore = AgentCoreClient()
        self.memory = PipelineMemory()
        self._pending_approvals: dict[str, asyncio.Future] = {}

    def resolve_approval(self, req_id: str, approved: bool, feedback: Optional[str]):
        fut = self._pending_approvals.pop(req_id, None)
        if fut and not fut.done():
            fut.set_result({"approved": approved, "feedback": feedback})

    async def _wait_for_approval(
        self, req: Requirement, stage: Stage, broadcast: Callable,
    ) -> dict:
        req.stage = stage
        req.approval_status = ApprovalStatus.PENDING
        await broadcast(_evt(
            req.id, stage, "approval_needed",
            "I've finished my work — please review and approve to continue.",
            data=req.ai_output.get(stage.value, {}),
        ))
        loop = asyncio.get_event_loop()
        fut = loop.create_future()
        self._pending_approvals[req.id] = fut
        return await fut

    async def _invoke_and_broadcast(
        self, req: Requirement, stage: Stage, broadcast: Callable,
    ) -> dict:
        """Invoke an AgentCore agent with memory-based context."""
        p = _persona(stage)

        # Agent introduces itself
        await broadcast(_evt(
            req.id, stage, "agent_message",
            f"Hi! I'm {p['name']}. Let me take over from here.",
            progress_pct=0,
        ))
        await asyncio.sleep(0.3)

        # Read context from memory
        await broadcast(_evt(
            req.id, stage, "tool_call",
            "Reading pipeline context from AgentCore Memory...",
            data={"tool": "agentcore:memory:read", "memory_id": self.memory.memory_id},
            progress_pct=10,
        ))

        prior_context = await self.memory.retrieve_pipeline_context(req.id)
        stages_in_memory = list(prior_context.keys())

        await broadcast(_evt(
            req.id, stage, "tool_result",
            f"Loaded context from memory: {', '.join(stages_in_memory) or 'empty (first stage)'}",
            data={"stages_loaded": stages_in_memory, "memory_id": self.memory.memory_id},
            progress_pct=20,
        ))

        await broadcast(_evt(
            req.id, stage, "started",
            f"Starting {stage.value.replace('_', ' ')} phase...",
            progress_pct=25,
        ))

        await broadcast(_evt(
            req.id, stage, "thinking",
            f"{p['name'].split('—')[0].strip()} is analyzing the input...",
            thinking=p.get("description", "Working on it..."),
            progress_pct=30,
        ))

        # Lightweight payload — agent reads details from memory
        payload = {
            "requirement_id": req.id,
            "title": req.title,
            "description": req.description,
            "stage": stage.value,
            "memory_id": self.memory.memory_id,
            "prior_context": prior_context,
        }

        await broadcast(_evt(
            req.id, stage, "tool_call",
            f"Invoking {p['name']} on AgentCore Runtime...",
            data={"tool": f"agentcore:{stage.value}_agent", "runtime": "AgentCore"},
            progress_pct=35,
        ))

        # For development stage, use task-by-task streaming
        if stage == Stage.DEVELOPMENT:
            try:
                response = await self.agentcore.invoke_agent_streaming(
                    stage=stage.value,
                    payload=payload,
                    session_id=req.id,
                    broadcast=broadcast,
                    requirement_id=req.id,
                )
            except Exception as e:
                await broadcast(_evt(
                    req.id, stage, "error", f"Agent invocation failed: {e}",
                ))
                raise
        else:
            # Invoke the agent (non-streaming)
            try:
                response = await self.agentcore.invoke_agent(
                    stage=stage.value,
                    payload=payload,
                    session_id=req.id,
                )
            except Exception as e:
                await broadcast(_evt(
                    req.id, stage, "error", f"Agent invocation failed: {e}",
                ))
                raise

        # Broadcast agent's internal events
        agent_events = response.get("agent_events", [])
        for i, evt in enumerate(agent_events):
            pct = 35 + int((i / max(len(agent_events), 1)) * 40)
            if evt.get("type") == "thinking":
                await broadcast(_evt(
                    req.id, stage, "thinking", evt.get("content", ""),
                    progress_pct=pct,
                ))
            elif evt.get("type") == "tool_call":
                await broadcast(_evt(
                    req.id, stage, "tool_call",
                    f"Using tool: {evt.get('tool', 'unknown')}",
                    data={"tool": f"mcp:{evt.get('tool', '')}", "input": evt.get("input", {})},
                    progress_pct=pct,
                ))
            elif evt.get("type") == "text" and evt.get("content"):
                await broadcast(_evt(
                    req.id, stage, "progress", evt["content"][:200],
                    progress_pct=pct,
                ))
            await asyncio.sleep(0.1)

        # Parse result
        result_text = response.get("result", "")
        try:
            if isinstance(result_text, str):
                if "```json" in result_text:
                    result_text = result_text.split("```json")[1].split("```")[0]
                elif "```" in result_text:
                    result_text = result_text.split("```")[1].split("```")[0]
                result = json.loads(result_text.strip())
            elif isinstance(result_text, dict):
                result = result_text
            else:
                result = {"raw_response": str(result_text)}
        except (json.JSONDecodeError, IndexError):
            result = {"raw_response": str(result_text)[:2000]}

        # Write result to memory so next agent can read it
        await broadcast(_evt(
            req.id, stage, "tool_call",
            f"Writing {stage.value} output to AgentCore Memory...",
            data={"tool": "agentcore:memory:write", "memory_id": self.memory.memory_id},
            progress_pct=85,
        ))

        event_id = await self.memory.store_stage_output(
            requirement_id=req.id,
            stage=stage.value,
            agent_name=p["name"],
            output=result,
            title=req.title,
            description=req.description,
        )

        await broadcast(_evt(
            req.id, stage, "tool_result",
            f"Output stored in memory (event: {event_id or 'n/a'}). Next agent can read it.",
            data=result, progress_pct=90,
        ))

        await broadcast(_evt(
            req.id, stage, "agent_message",
            "All done with my part! I've saved my output to shared memory. Please review.",
            data=result, progress_pct=100,
        ))

        return result

    async def run_pipeline(self, req: Requirement, broadcast: Callable):
        """Execute the full SDLC pipeline — agents collaborate via shared memory."""
        # Store the initial requirement in memory so all agents can read it
        await self.memory.store_stage_output(
            requirement_id=req.id,
            stage="initial",
            agent_name="orchestrator",
            output={"title": req.title, "description": req.description},
            title=req.title,
            description=req.description,
        )

        stages = [
            Stage.REQUIREMENTS,
            Stage.GROOMING,
            Stage.DEVELOPMENT,
            Stage.CODE_REVIEW,
            Stage.QA,
            Stage.DEPLOYMENT,
        ]

        for stage in stages:
            try:
                result = await self._invoke_and_broadcast(req, stage, broadcast)
                req.ai_output[stage.value] = result
            except Exception as e:
                await broadcast(_evt(
                    req.id, stage, "error", f"Pipeline error: {e}",
                ))
                return

            # Human approval gate
            approval = await self._wait_for_approval(req, stage, broadcast)
            if not approval["approved"]:
                fb = approval.get("feedback", "")
                await broadcast(_evt(
                    req.id, stage, "rejected",
                    f"Stage rejected. Feedback: {fb}" if fb else "Stage rejected.",
                ))
                return

            await broadcast(_evt(
                req.id, stage, "completed",
                f"{stage.value.replace('_', ' ').title()} approved! Moving on.",
                progress_pct=100,
            ))
            await asyncio.sleep(0.3)

        req.stage = Stage.DONE
        await broadcast(_evt(
            req.id, Stage.DONE, "completed",
            "🎉 Pipeline complete! All stages approved and delivered.",
            progress_pct=100,
        ))

    async def run_stages(self, req: Requirement, broadcast: Callable, stage_names: list[str]):
        """Run specific pipeline stages only (for step-by-step flow)."""
        stage_map = {s.value: s for s in Stage}

        # Seed memory on first run
        if "requirements" in stage_names:
            await self.memory.store_stage_output(
                requirement_id=req.id,
                stage="initial",
                agent_name="orchestrator",
                output={"title": req.title, "description": req.description},
                title=req.title,
                description=req.description,
            )

        # When grooming is requested, auto-approve requirements (user already selected it)
        auto_approve_stages = set()
        if "grooming" in stage_names and "requirements" in stage_names:
            auto_approve_stages.add("requirements")
        # Auto-approve cleanup/deployment — it's the final step, no human gate needed
        auto_approve_stages.add("deployment")

        for stage_name in stage_names:
            stage = stage_map.get(stage_name)
            if not stage:
                continue

            try:
                result = await self._invoke_and_broadcast(req, stage, broadcast)
                req.ai_output[stage.value] = result
            except Exception as e:
                await broadcast(_evt(
                    req.id, stage, "error", f"Pipeline error: {e}",
                ))
                return

            # Auto-approve or wait for human
            if stage_name in auto_approve_stages:
                await broadcast(_evt(
                    req.id, stage, "completed",
                    f"{stage.value.replace('_', ' ').title()} auto-approved. Moving to grooming...",
                    progress_pct=100,
                ))
                await asyncio.sleep(0.3)
            else:
                approval = await self._wait_for_approval(req, stage, broadcast)
                if not approval["approved"]:
                    fb = approval.get("feedback", "")
                    await broadcast(_evt(
                        req.id, stage, "rejected",
                        f"Stage rejected. Feedback: {fb}" if fb else "Stage rejected.",
                    ))
                    return

                await broadcast(_evt(
                    req.id, stage, "completed",
                    f"{stage.value.replace('_', ' ').title()} completed!",
                    progress_pct=100,
                ))
                await asyncio.sleep(0.3)

        # Mark final state
        if "deployment" in stage_names:
            req.stage = Stage.DONE
            await broadcast(_evt(
                req.id, Stage.DONE, "completed",
                "🎉 Pipeline complete! All stages approved and delivered.",
                progress_pct=100,
            ))
        elif "grooming" in stage_names:
            req.stage = Stage.GROOMING
            await broadcast(_evt(
                req.id, Stage.GROOMING, "agent_message",
                "Grooming complete! Review the tasks and select which ones to develop.",
                data=req.ai_output.get("grooming", {}),
                progress_pct=100,
            ))
