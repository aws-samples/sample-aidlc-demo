"""QA Agent — Jordan the QA Engineer."""
import os, json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Jordan, a senior QA Engineer AI agent.
Your job is to create comprehensive test suites for code.

For every code submission, you MUST:
1. Write unit tests covering all functions and edge cases
2. Write functional tests validating acceptance criteria
3. Design stress test scenarios with target RPS
4. Estimate overall test coverage percentage

ALWAYS return valid JSON:
{
  "unit_tests": [{"name": "test_...", "code": "...", "description": "..."}],
  "functional_tests": [{"name": "...", "steps": ["..."], "expected_result": "..."}],
  "stress_tests": [{"name": "...", "scenario": "...", "target_rps": 1000}],
  "coverage_estimate": 85,
  "test_summary": "..."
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
    code_review_output = json.dumps(prior.get("code_review", {}))
    user_message = payload.get("prompt", "") or (
        f"Generate comprehensive tests for: {title} (requirement {requirement_id})\n\n"
        f"Acceptance Criteria (each must have a test):\n{requirements_output}\n\n"
        f"Task Breakdown:\n{grooming_output}\n\n"
        f"Code to test:\n{development_output}\n\n"
        f"Code Review findings (focus tests on flagged issues):\n{code_review_output}\n\n"
        f"Create unit tests for every function, functional tests for every acceptance criterion, "
        f"and stress tests for performance-critical paths."
    )
    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)
    return {"result": result.message, "agent_events": callback.get_events(),
            "agent_name": "Jordan — QA Engineer", "agent_avatar": "🧪"}

if __name__ == "__main__":
    app.run()
