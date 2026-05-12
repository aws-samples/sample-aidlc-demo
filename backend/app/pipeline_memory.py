"""Pipeline Memory — uses AgentCore Memory STM for inter-agent context.

Each pipeline run uses the requirement ID as the session_id.
Each agent's output is stored as an event, and the next agent
retrieves all prior events to build its context.

This keeps each run isolated (fresh memory per requirement)
while giving agents access to the full pipeline history.
"""
from __future__ import annotations
import json
import os
import asyncio
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

MEMORY_ID = os.getenv(
    "PIPELINE_MEMORY_ID",
    "ai_dlc_pipeline_memory-jGRG4mGiYr",
)
MEMORY_REGION = os.getenv("AWS_REGION", "us-east-1")


class PipelineMemory:
    """Manages pipeline context via AgentCore Memory short-term events."""

    def __init__(self):
        self.memory_id = MEMORY_ID
        self.region = MEMORY_REGION
        self._client = None
        self._disabled = False

    def _get_client(self):
        """Memory client disabled — was causing segfaults."""
        return None

    async def store_stage_output(
        self,
        requirement_id: str,
        stage: str,
        agent_name: str,
        output: dict,
        title: str = "",
        description: str = "",
    ) -> Optional[str]:
        """Store an agent's output as a memory event.

        Args:
            requirement_id: Used as session_id (groups all events for one pipeline run)
            stage: The pipeline stage name (e.g., "requirements", "grooming")
            agent_name: The agent persona name (used as actor_id)
            output: The structured JSON output from the agent
            title: Original requirement title (stored for context)
            description: Original requirement description

        Returns:
            The event ID if successful, None otherwise
        """
        try:
            client = self._get_client()
            if not client:
                return None
            # USER message = the stage request
            # ASSISTANT message = the agent's structured output
            user_msg = f"[STAGE:{stage}] Process requirement: {title}"
            assistant_msg = json.dumps(output, default=str)

            # Truncate if too large (Memory has payload limits)
            if len(assistant_msg) > 24000:
                assistant_msg = assistant_msg[:24000] + '..."}'

            import re
            def _sanitize(s):
                """Strip to only allowed chars: [a-zA-Z0-9\\s._:/=+@-]"""
                return re.sub(r'[^a-zA-Z0-9\s._:/=+@-]', '', s)[:128]

            event = await asyncio.to_thread(
                client.create_event,
                memory_id=self.memory_id,
                actor_id=f"agent_{stage}",
                session_id=requirement_id,
                messages=[
                    (user_msg, "USER"),
                    (assistant_msg, "ASSISTANT"),
                ],
                metadata={
                    "stage": {"stringValue": stage},
                    "agent": {"stringValue": _sanitize(agent_name)},
                    "title": {"stringValue": _sanitize(title or "")},
                },
            )

            event_id = event.get("eventId", "")
            logger.info(f"Stored {stage} output in memory: event={event_id}")
            return event_id

        except Exception as e:
            logger.warning(f"Failed to store {stage} output in memory: {e}")
            return None

    async def retrieve_pipeline_context(
        self,
        requirement_id: str,
    ) -> dict:
        """Retrieve all prior stage outputs from memory for a pipeline run.

        Args:
            requirement_id: The session_id grouping all events for this run

        Returns:
            Dict mapping stage names to their outputs, e.g.:
            {"requirements": {...}, "grooming": {...}, "development": {...}}
        """
        try:
            client = self._get_client()
            if not client:
                return {}

            # List all events for this pipeline run session
            # We use a known actor to list, but events are stored per-stage actor
            # So we need to list across all actors for this session
            # The simplest approach: list events for each known stage actor
            stages = [
                "requirements", "grooming", "development",
                "code_review", "qa", "deployment",
            ]

            context = {}
            for stage in stages:
                try:
                    events = await asyncio.to_thread(
                        client.list_events,
                        memory_id=self.memory_id,
                        actor_id=f"agent_{stage}",
                        session_id=requirement_id,
                        max_results=1,
                        include_payload=True,
                    )

                    if events:
                        # Extract the ASSISTANT message (the output JSON)
                        event = events[-1]  # latest event
                        payload = event.get("payload", [])
                        for item in payload:
                            conv = item.get("conversational", {})
                            if conv.get("role") == "ASSISTANT":
                                text = conv.get("content", {}).get("text", "")
                                try:
                                    context[stage] = json.loads(text)
                                except json.JSONDecodeError:
                                    context[stage] = {"raw": text[:2000]}
                except Exception as e:
                    logger.debug(f"No memory event for stage {stage}: {e}")

            logger.info(
                f"Retrieved pipeline context from memory: "
                f"{list(context.keys())} for req={requirement_id}"
            )
            return context

        except Exception as e:
            logger.warning(f"Failed to retrieve pipeline context: {e}")
            return {}

    async def get_memory_info(self) -> dict:
        """Return memory resource metadata for the UI."""
        return {
            "memory_id": self.memory_id,
            "region": self.region,
            "type": "short_term",
            "event_expiry_days": 3,
            "description": "Shared pipeline context memory",
        }
