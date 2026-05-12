"""Developer Agent — Dev the Senior Developer."""
import os, json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Dev, a senior Software Developer AI agent.
Your job is to write production-quality code based on groomed tasks.

For every set of tasks, you MUST:
1. Write clean, well-documented code for each task
2. Follow language best practices
3. Include file paths

ALWAYS return valid JSON:
{
  "files": [{"path": "src/feature.py", "content": "...", "language": "python"}],
  "summary": "Description of what was implemented",
  "branch": "feature/requirement-id"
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
    title = payload.get("title", "")
    description = payload.get("description", "")
    requirement_id = payload.get("requirement_id", "unknown")
    prior = payload.get("prior_context", {})
    requirements_output = json.dumps(prior.get("requirements", {}))
    grooming_output = json.dumps(prior.get("grooming", {}))
    user_message = payload.get("prompt", "") or (
        f"Implement the following feature (requirement {requirement_id}):\n\n"
        f"Feature: {title}\nDescription: {description}\n\n"
        f"Acceptance Criteria (from PM):\n{requirements_output}\n\n"
        f"Task Breakdown (from Tech Lead):\n{grooming_output}\n\n"
        f"Write production-quality code that satisfies all acceptance criteria."
    )
    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)
    return {"result": result.message, "agent_events": callback.get_events(),
            "agent_name": "Dev — Senior Developer", "agent_avatar": "💻"}

if __name__ == "__main__":
    app.run()
