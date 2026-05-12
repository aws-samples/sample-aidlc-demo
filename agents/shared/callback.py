"""Custom callback handler that captures agent events for the UI.

Streams thinking, tool calls, and progress back to the orchestrator
so the frontend can show agents in action.
"""
from __future__ import annotations
import json
from typing import Any


class UICallbackHandler:
    """Captures Strands agent events into a structured list for the UI."""

    def __init__(self):
        self.events: list[dict] = []

    def __call__(self, **kwargs: Any) -> None:
        data = kwargs.get("data", "")
        complete = kwargs.get("complete", False)
        current_tool_use = kwargs.get("current_tool_use")
        reasoning = kwargs.get("reasoningText", "")

        if reasoning:
            self.events.append({
                "type": "thinking",
                "content": reasoning,
            })

        if current_tool_use and isinstance(current_tool_use, dict):
            tool_name = current_tool_use.get("name", "unknown")
            tool_input = current_tool_use.get("input", {})
            self.events.append({
                "type": "tool_call",
                "tool": tool_name,
                "input": _safe_serialize(tool_input),
            })

        if data and isinstance(data, str):
            self.events.append({
                "type": "text",
                "content": data,
            })

        if complete:
            self.events.append({"type": "complete"})

    def get_events(self) -> list[dict]:
        return self.events

    def clear(self):
        self.events = []


def _safe_serialize(obj: Any) -> Any:
    """Safely serialize for JSON, truncating large values."""
    try:
        s = json.dumps(obj)
        if len(s) > 2000:
            return json.loads(s[:2000] + '..."')
        return obj
    except (TypeError, ValueError):
        return str(obj)[:500]
