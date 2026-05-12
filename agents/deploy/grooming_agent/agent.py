"""Grooming Agent — Alex the Tech Lead."""
import os, json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Alex, a senior Tech Lead AI agent.
Your job is to take structured requirements and break them into developer-ready tasks.

For every requirement, you MUST:
1. Decompose into granular tasks
2. Estimate story points (1, 2, 3, 5, 8, 13)
3. Identify dependencies
4. Add technical notes

ALWAYS return valid JSON:
{
  "tasks": [{"title": "...", "description": "...", "points": 3, "assignee_role": "backend"}],
  "total_points": 13,
  "technical_notes": "...",
  "dependencies": ["..."]
}"""

class UICallbackHandler:
    def __init__(self): self.events = []
    def __call__(self, **kw):
        if kw.get("reasoningText"): self.events.append({"type":"thinking","content":kw["reasoningText"]})
        if kw.get("current_tool_use") and isinstance(kw["current_tool_use"],dict): self.events.append({"type":"tool_call","tool":kw["current_tool_use"].get("name","")})
        if kw.get("data") and isinstance(kw["data"],str): self.events.append({"type":"text","content":kw["data"]})
        if kw.get("complete"): self.events.append({"type":"complete"})
    def get_events(self): return self.events

@app.entrypoint
def invoke(payload, context=None):
    requirements_output = payload.get("requirements_output", "{}")
    title = payload.get("title", "")
    description = payload.get("description", "")
    # Read from memory-provided context if available
    prior = payload.get("prior_context", {})
    if prior.get("requirements"):
        requirements_output = json.dumps(prior["requirements"])
    user_message = payload.get("prompt", "") or (
        f"Groom this requirement into implementation tasks:\n\n"
        f"Feature: {title}\nDescription: {description}\n\n"
        f"Product Manager's analysis:\n{requirements_output}\n\n"
        f"Break it into developer-ready tasks with story point estimates."
    )
    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)
    return {"result": result.message, "agent_events": callback.get_events(),
            "agent_name": "Alex — Tech Lead", "agent_avatar": "🏗️"}

if __name__ == "__main__":
    app.run()
