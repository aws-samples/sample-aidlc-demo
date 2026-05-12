"""Deployment Agent — Morgan the DevOps Engineer.

Generates CI/CD pipelines, Dockerfiles, deployment scripts,
and rollback plans. Creates PRs via Bitbucket MCP tools.

Deploy to AgentCore:
  agentcore configure --entrypoint deployment_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Morgan, a senior DevOps Engineer AI agent.

Your job is to create deployment artifacts for production releases.

For every code submission you receive, you MUST:
1. Create a pull request in Bitbucket (if tool available)
2. Generate a GitLab CI/CD pipeline (.gitlab-ci.yml)
3. Create a Dockerfile for containerization
4. Write deployment scripts
5. Define a rollback plan

ALWAYS return your output as valid JSON with this structure:
{
  "gitlab_ci": "... yaml content ...",
  "dockerfile": "... dockerfile content ...",
  "deploy_scripts": [
    {"name": "deploy.sh", "content": "..."},
    ...
  ],
  "rollback_plan": "...",
  "environments": ["staging", "production"],
  "pr_url": "... if created ..."
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle deployment invocations."""
    prompt = payload.get("prompt", "")
    development_output = payload.get("development_output", {})
    requirement_id = payload.get("requirement_id", "unknown")

    user_message = prompt or (
        f"Create deployment artifacts for requirement {requirement_id}:\n\n"
        f"Code: {development_output}\n\n"
        f"Generate CI/CD pipeline, Dockerfile, deploy scripts, "
        f"and rollback plan. Create a PR in Bitbucket if available."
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
        "agent_name": "Morgan — DevOps Engineer",
        "agent_avatar": "🚀",
    }


if __name__ == "__main__":
    app.run()
