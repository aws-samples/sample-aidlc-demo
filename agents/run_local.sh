#!/bin/bash
# Run all AI-DLC agents locally for development.
# Each agent runs on a different port so the orchestrator can invoke them.
#
# Usage:
#   chmod +x run_local.sh
#   ./run_local.sh

set -e

echo "========================================="
echo "  AI-DLC — Starting Agents Locally"
echo "========================================="
echo ""

# Port assignments match AgentCoreClient.local_ports
declare -A AGENTS
AGENTS=(
  ["requirements_agent.py"]=8081
  ["grooming_agent.py"]=8082
  ["developer_agent.py"]=8083
  ["code_review_agent.py"]=8084
  ["qa_agent.py"]=8085
  ["deployment_agent.py"]=8086
)

PIDS=()

cleanup() {
  echo ""
  echo "Shutting down agents..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  echo "Done."
  exit 0
}

trap cleanup SIGINT SIGTERM

for agent in "${!AGENTS[@]}"; do
  port="${AGENTS[$agent]}"
  echo "Starting $agent on port $port..."
  PORT=$port python "$agent" &
  PIDS+=($!)
done

echo ""
echo "All agents running. Press Ctrl+C to stop."
echo ""
echo "Agent endpoints:"
for agent in "${!AGENTS[@]}"; do
  port="${AGENTS[$agent]}"
  name="${agent%.py}"
  echo "  $name → http://localhost:$port/invocations"
done
echo ""

# Wait for all background processes
wait
