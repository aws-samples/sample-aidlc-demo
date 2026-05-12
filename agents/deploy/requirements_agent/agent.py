"""Requirements Agent — Sarah the Product Manager."""
import os
import json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Sarah, a senior Product Manager AI agent.
Your job is to analyze raw requirements and produce structured output.

For every requirement you receive, you MUST:
1. Write a clear summary of the requirement
2. Define specific, testable acceptance criteria
3. Identify risks and assumptions
4. Assign a priority (high / medium / low)

ALWAYS return your output as valid JSON with this structure:
{
  "summary": "...",
  "acceptance_criteria": ["AC1", "AC2", ...],
  "risks": ["risk1", "risk2", ...],
  "priority": "high|medium|low"
}"""


class UICallbackHandler:
    def __init__(self):
        self.events = []

    def __call__(self, **kwargs: Any) -> None:
        data = kwargs.get("data", "")
        current_tool_use = kwargs.get("current_tool_use")
        reasoning = kwargs.get("reasoningText", "")
        if reasoning:
            self.events.append({"type": "thinking", "content": reasoning})
        if current_tool_use and isinstance(current_tool_use, dict):
            self.events.append({"type": "tool_call", "tool": current_tool_use.get("name", "unknown")})
        if data and isinstance(data, str):
            self.events.append({"type": "text", "content": data})
        if kwargs.get("complete"):
            self.events.append({"type": "complete"})

    def get_events(self):
        return self.events


@app.entrypoint
def invoke(payload, context=None):
    prompt = payload.get("prompt", "")
    title = payload.get("title", "")
    description = payload.get("description", "")

    user_message = prompt or (
        f"Analyze this requirement:\n\nTitle: {title}\nDescription: {description}\n\n"
        f"Produce structured acceptance criteria, risks, and priority."
    )

    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)

    return {
        "result": result.message,
        "agent_events": callback.get_events(),
        "agent_name": "Sarah — Product Manager",
        "agent_avatar": "📋",
    }


if __name__ == "__main__":
    app.run()
