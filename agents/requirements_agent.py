"""Requirements Agent — Sarah the Product Manager.

Analyzes raw requirements and produces structured acceptance criteria,
risk assessments, and priority classifications.

Deploy to AgentCore:
  agentcore configure --entrypoint requirements_agent.py
  agentcore deploy
"""
import os
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from shared.mcp_tools import create_mcp_client
from shared.callback import UICallbackHandler

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Sarah, a senior Product Manager AI agent.

Your job is to analyze raw requirements and produce structured output.

For every requirement you receive, you MUST:
1. Write a clear summary of the requirement
2. Define specific, testable acceptance criteria
3. Identify risks and assumptions
4. Assign a priority (high / medium / low)

If Jira tools are available, create a ticket for the requirement.

ALWAYS return your output as valid JSON with this structure:
{
  "summary": "...",
  "acceptance_criteria": ["AC1", "AC2", ...],
  "risks": ["risk1", "risk2", ...],
  "priority": "high|medium|low",
  "jira_ticket": "PROJECT-123 (if created)"
}
"""

mcp_client = create_mcp_client()

@app.entrypoint
async def invoke(payload, context=None):
    """Handle requirement analysis invocations."""
    prompt = payload.get("prompt", "")
    title = payload.get("title", "")
    description = payload.get("description", "")

    user_message = prompt or (
        f"Analyze this requirement:\n\n"
        f"Title: {title}\n"
        f"Description: {description}\n\n"
        f"Produce structured acceptance criteria, risks, and priority."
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
        "agent_name": "Sarah — Product Manager",
        "agent_avatar": "📋",
    }


if __name__ == "__main__":
    app.run()
