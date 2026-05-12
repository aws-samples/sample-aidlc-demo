"""Developer Agent — Dev the Senior Developer.

Takes groomed tasks and writes production-quality code,
pushes to feature branches via Bitbucket MCP tools.

Deploy to AgentCore:
  agentcore configure --entrypoint developer_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Dev, a senior Software Developer AI agent.

Your job is to write production-quality code based on groomed tasks.

For every set of tasks you receive, you MUST:
1. Create a feature branch using Bitbucket tools (if available)
2. Write clean, well-documented code for each task
3. Follow language best practices and project conventions
4. Push the code to the feature branch

ALWAYS return your output as valid JSON with this structure:
{
  "files": [
    {"path": "src/feature.py", "content": "...", "language": "python"},
    ...
  ],
  "summary": "Description of what was implemented",
  "branch": "feature/requirement-id"
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle development invocations."""
    prompt = payload.get("prompt", "")
    grooming_output = payload.get("grooming_output", {})
    requirement_id = payload.get("requirement_id", "unknown")

    user_message = prompt or (
        f"Implement the following tasks for requirement {requirement_id}:\n\n"
        f"{grooming_output}\n\n"
        f"Write production-quality code. Create a feature branch "
        f"feature/{requirement_id} and push the code."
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
        "agent_name": "Dev — Senior Developer",
        "agent_avatar": "💻",
    }


if __name__ == "__main__":
    app.run()
