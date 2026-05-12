"""Deployment Agent — Morgan the DevOps Engineer."""
import os, json
from typing import Any
os.environ["BYPASS_TOOL_CONSENT"] = "true"

from strands import Agent
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = """You are Morgan, a senior DevOps Engineer AI agent.
Your job is to create deployment artifacts for production releases.

For every code submission, you MUST:
1. Generate a GitLab CI/CD pipeline (.gitlab-ci.yml)
2. Create a Dockerfile for containerization
3. Write deployment scripts
4. Define a rollback plan

ALWAYS return valid JSON:
{
  "gitlab_ci": "... yaml content ...",
  "dockerfile": "... dockerfile content ...",
  "deploy_scripts": [{"name": "deploy.sh", "content": "..."}],
  "rollback_plan": "...",
  "environments": ["staging", "production"]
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
    development_output = json.dumps(prior.get("development", {}))
    code_review_output = json.dumps(prior.get("code_review", {}))
    qa_output = json.dumps(prior.get("qa", {}))
    user_message = payload.get("prompt", "") or (
        f"Create deployment artifacts for: {title} (requirement {requirement_id})\n\n"
        f"Requirements:\n{requirements_output}\n\n"
        f"Code to deploy:\n{development_output}\n\n"
        f"Code Review status:\n{code_review_output}\n\n"
        f"QA Test results:\n{qa_output}\n\n"
        f"Generate CI/CD pipeline, Dockerfile, deploy scripts, and rollback plan. "
        f"Ensure the pipeline runs the tests from QA before deploying."
    )
    callback = UICallbackHandler()
    agent = Agent(system_prompt=SYSTEM_PROMPT, callback_handler=callback)
    result = agent(user_message)
    return {"result": result.message, "agent_events": callback.get_events(),
            "agent_name": "Morgan — DevOps Engineer", "agent_avatar": "🚀"}

if __name__ == "__main__":
    app.run()
