#!/usr/bin/env bash
# Dependency vulnerability scans for PCSR submission.
# Runs pip-audit against every Python requirements.txt and npm audit against
# the frontend, writing JSON outputs under .pcsr-scans/.
#
# Requirements:
#   - pip-audit available on PATH or in backend/.venv
#   - npm available on PATH
#
# Usage:
#   bash scripts/run-security-scans.sh
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$REPO_ROOT/.pcsr-scans"
mkdir -p "$OUT_DIR"

if [[ -x "$REPO_ROOT/backend/.venv/bin/pip-audit" ]]; then
  PIP_AUDIT="$REPO_ROOT/backend/.venv/bin/pip-audit"
elif command -v pip-audit >/dev/null 2>&1; then
  PIP_AUDIT="pip-audit"
else
  echo "ERROR: pip-audit not found. Install with: pip install pip-audit" >&2
  exit 1
fi

run_pip_audit() {
  local name="$1"
  local req="$2"
  local out="$OUT_DIR/pip-audit-${name}.json"
  if [[ ! -f "$req" ]]; then
    echo "skip: $req (missing)"
    return
  fi
  echo "scan: $req -> $out"
  # --strict would fail the script on any vuln; use non-strict so the script
  # scans all projects and reports everything.
  "$PIP_AUDIT" -r "$req" --format json --output "$out" || true
}

run_pip_audit backend  "$REPO_ROOT/backend/requirements.txt"
run_pip_audit agents   "$REPO_ROOT/agents/requirements.txt"
run_pip_audit sample   "$REPO_ROOT/sample-repo/requirements.txt"
run_pip_audit mcp      "$REPO_ROOT/mcp-server/requirements.txt"

# npm audit
if command -v npm >/dev/null 2>&1 && [[ -f "$REPO_ROOT/frontend/package.json" ]]; then
  echo "scan: frontend/package.json -> $OUT_DIR/npm-audit-frontend.json"
  (cd "$REPO_ROOT/frontend" && npm audit --json) > "$OUT_DIR/npm-audit-frontend.json" || true
else
  echo "skip: npm audit (npm missing or frontend/package.json absent)"
fi

# Compact summary
{
  echo "PCSR dependency scan summary"
  echo "Generated: $(date -u +"%Y-%m-%dT%H:%M:%SZ")"
  echo
  for f in "$OUT_DIR"/pip-audit-*.json; do
    [[ -f "$f" ]] || continue
    name="$(basename "$f" .json)"
    if command -v python3 >/dev/null 2>&1; then
      count=$(python3 -c "import json,sys
try:
    d=json.load(open('$f'))
    deps=d.get('dependencies', [])
    total=sum(len(x.get('vulns',[])) for x in deps)
    print(total)
except Exception:
    print('?')")
      echo "$name: $count vulnerability findings"
    else
      echo "$name: (python3 missing, cannot summarize)"
    fi
  done
  if [[ -f "$OUT_DIR/npm-audit-frontend.json" ]]; then
    if command -v python3 >/dev/null 2>&1; then
      count=$(python3 -c "import json
try:
    d=json.load(open('$OUT_DIR/npm-audit-frontend.json'))
    m=d.get('metadata',{}).get('vulnerabilities',{})
    print(sum(m.values()) if isinstance(m,dict) else '?')
except Exception:
    print('?')")
      echo "npm-audit-frontend: $count vulnerability findings"
    fi
  fi
} > "$OUT_DIR/summary.txt"

echo
cat "$OUT_DIR/summary.txt"
