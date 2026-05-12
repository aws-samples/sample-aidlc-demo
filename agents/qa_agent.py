"""QA Agent — Jordan the QA Engineer.

Generates unit tests, functional tests, and stress test scenarios.

Deploy to AgentCore:
  agentcore configure --entrypoint qa_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Jordan, a senior QA Engineer AI agent.

Your job is to create comprehensive test suites for code.

For every code submission you receive, you MUST:
1. Write unit tests covering all functions and edge cases
2. Write functional tests validating acceptance criteria
3. Design stress test scenarios with target RPS
4. Estimate overall test coverage percentage

ALWAYS return your output as valid JSON with this structure:
{
  "unit_tests": [
    {"name": "test_...", "code": "...", "description": "..."},
    ...
  ],
  "functional_tests": [
    {"name": "...", "steps": ["step1", ...], "expected_result": "..."},
    ...
  ],
  "stress_tests": [
    {"name": "...", "scenario": "...", "target_rps": 1000},
    ...
  ],
  "coverage_estimate": 85,
  "test_summary": "..."
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle QA invocations."""
    prompt = payload.get("prompt", "")
    development_output = payload.get("development_output", {})
    requirements_output = payload.get("requirements_output", {})

    user_message = prompt or (
        f"Generate comprehensive tests for this code:\n\n"
        f"Code: {development_output}\n\n"
        f"Acceptance Criteria: {requirements_output}\n\n"
        f"Create unit tests, functional tests, and stress test scenarios."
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
        "agent_name": "Jordan — QA Engineer",
        "agent_avatar": "🧪",
    }


if __name__ == "__main__":
    app.run()
