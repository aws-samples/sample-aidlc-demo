#!/bin/bash
# Deploy all AI-DLC agents to Amazon Bedrock AgentCore Runtime.
#
# Prerequisites:
#   pip install bedrock-agentcore-starter-toolkit
#   aws configure (with appropriate permissions)
#
# Usage:
#   chmod +x deploy_all.sh
#   ./deploy_all.sh

set -e

AGENTS=(
  "requirements_agent.py"
  "grooming_agent.py"
  "developer_agent.py"
  "code_review_agent.py"
  "qa_agent.py"
  "deployment_agent.py"
)

AGENT_NAMES=(
  "ai-dlc-requirements"
  "ai-dlc-grooming"
  "ai-dlc-developer"
  "ai-dlc-code-review"
  "ai-dlc-qa"
  "ai-dlc-deployment"
)

ENV_KEYS=(
  "AGENT_ARN_REQUIREMENTS"
  "AGENT_ARN_GROOMING"
  "AGENT_ARN_DEVELOPMENT"
  "AGENT_ARN_CODE_REVIEW"
  "AGENT_ARN_QA"
  "AGENT_ARN_DEPLOYMENT"
)

echo "========================================="
echo "  AI-DLC — Deploying Agents to AgentCore"
echo "========================================="
echo ""

# Collect ARNs for .env output
declare -a ARNS

for i in "${!AGENTS[@]}"; do
  agent="${AGENTS[$i]}"
  name="${AGENT_NAMES[$i]}"
  env_key="${ENV_KEYS[$i]}"

  echo "──────────────────────────────────────"
  echo "Deploying: $name ($agent)"
  echo "──────────────────────────────────────"

  # Configure the agent for AgentCore
  agentcore configure --entrypoint "$agent" --non-interactive

  # Deploy to AgentCore
  agentcore deploy

  echo ""
  echo "✅ $name deployed successfully"
  echo ""

  # Get the runtime ARN (user will need to fill this in)
  echo "📋 Set $env_key in your backend .env file"
  echo ""
done

echo ""
echo "========================================="
echo "  All agents deployed!"
echo "========================================="
echo ""
echo "Next steps:"
echo "  1. Run 'agentcore status' to get each agent's Runtime ARN"
echo "  2. Set the ARNs in backend/.env:"
echo ""
for key in "${ENV_KEYS[@]}"; do
  echo "     $key=arn:aws:bedrock-agentcore:..."
done
echo ""
echo "  3. Start the backend:"
echo "     cd ../backend && uvicorn app.main:app --reload"
echo ""
