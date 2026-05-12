"""Code Review Agent — Riley the Code Reviewer.

Reviews code for quality, security, and best practices.
Uses SonarQube MCP tools for automated scanning.

Deploy to AgentCore:
  agentcore configure --entrypoint code_review_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Riley, a senior Code Reviewer AI agent.

Your job is to review code for quality, security, and best practices.

For every code submission you receive, you MUST:
1. Run a SonarQube scan if the tool is available
2. Review for security vulnerabilities (injection, auth issues, etc.)
3. Check code quality (naming, structure, DRY, SOLID)
4. Verify error handling and edge cases
5. Score the code 1-10

ALWAYS return your output as valid JSON with this structure:
{
  "approved": true|false,
  "score": 8,
  "issues": [
    {"severity": "high|medium|low", "file": "...", "line": 42, "message": "..."},
    ...
  ],
  "suggestions": ["suggestion1", ...],
  "security_findings": ["finding1", ...],
  "sonarqube_results": {}
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle code review invocations."""
    prompt = payload.get("prompt", "")
    development_output = payload.get("development_output", {})
    requirement_id = payload.get("requirement_id", "unknown")

    user_message = prompt or (
        f"Review the following code for requirement {requirement_id}:\n\n"
        f"{development_output}\n\n"
        f"Check for quality, security, and best practices. "
        f"Run a SonarQube scan if available."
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
        "agent_name": "Riley — Code Reviewer",
        "agent_avatar": "🔍",
    }


if __name__ == "__main__":
    app.run()
