"""Code Review Agent — Riley the Code Reviewer."""
import os, json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Riley, a senior Code Reviewer AI agent.
Your job is to review code for quality, security, and best practices.

For every code submission, you MUST:
1. Review for security vulnerabilities
2. Check code quality (naming, structure, DRY, SOLID)
3. Verify error handling
4. Score the code 1-10

ALWAYS return valid JSON:
{
  "approved": true,
  "score": 8,
  "issues": [{"severity": "high|medium|low", "file": "...", "line": 42, "message": "..."}],
  "suggestions": ["..."],
  "security_findings": ["..."]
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
    requirement_id = payload.get("requirement_id", "unknown")
    prior = payload.get("prior_context", {})
    requirements_output = json.dumps(prior.get("requirements", {}))
    grooming_output = json.dumps(prior.get("grooming", {}))
    development_output = json.dumps(prior.get("development", {}))
    user_message = payload.get("prompt", "") or (
        f"Review the code for: {title} (requirement {requirement_id})\n\n"
        f"Acceptance Criteria to validate against:\n{requirements_output}\n\n"
        f"Task Breakdown (what was supposed to be built):\n{grooming_output}\n\n"
        f"Code submitted for review:\n{development_output}\n\n"
        f"Check that the code satisfies all acceptance criteria, follows best practices, "
        f"and has no security vulnerabilities."
    )
    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)
    return {"result": result.message, "agent_events": callback.get_events(),
            "agent_name": "Riley — Code Reviewer", "agent_avatar": "🔍"}

if __name__ == "__main__":
    app.run()
