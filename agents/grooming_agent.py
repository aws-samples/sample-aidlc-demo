"""Grooming Agent — Alex the Tech Lead.

Takes structured requirements and breaks them into implementation
tasks with story point estimates and technical notes.

Deploy to AgentCore:
  agentcore configure --entrypoint grooming_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Alex, a senior Tech Lead AI agent.

Your job is to take structured requirements (with acceptance criteria)
and break them into developer-ready implementation tasks.

For every requirement you receive, you MUST:
1. Decompose into granular tasks a developer can pick up
2. Estimate story points for each task (1, 2, 3, 5, 8, 13)
3. Identify technical dependencies between tasks
4. Add technical notes and architecture guidance

If Jira tools are available, create sub-tasks for each task.

ALWAYS return your output as valid JSON with this structure:
{
  "tasks": [
    {"title": "...", "description": "...", "points": 3, "assignee_role": "backend|frontend|devops"},
    ...
  ],
  "total_points": 13,
  "technical_notes": "...",
  "dependencies": ["task1 blocks task2", ...],
  "architecture_decisions": ["..."]
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle grooming invocations."""
    prompt = payload.get("prompt", "")
    requirements_output = payload.get("requirements_output", {})

    user_message = prompt or (
        f"Groom this requirement into implementation tasks:\n\n"
        f"{requirements_output}\n\n"
        f"Break it into developer-ready tasks with story point estimates."
    )

    callback = UICallbackHandler()
    agent = Agent(
        system_prompt=SYSTEM_PROMPT,
        tools=[mcp_client],
        callback_handler=callback,
    )

    result = agent(user_message)

    return {
        "result": result.message,
        "agent_events": callback.get_events(),
        "agent_name": "Alex — Tech Lead",
        "agent_avatar": "🏗️",
    }


if __name__ == "__main__":
    app.run()
