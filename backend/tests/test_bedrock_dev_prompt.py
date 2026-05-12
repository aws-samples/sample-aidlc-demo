"""Integration test: reproduces the development-stage Bedrock call.

This test fires the exact prompt used by `_invoke_demo_streaming` in
`app.agentcore_client` for the Price Range Slider requirement, then runs
the response through the same `_parse_json_response` logic the backend uses.

It's designed to surface the silent "files: [] / JSON parse recovered"
failure the UI was showing. On failure it prints the raw model text and
the exact JSON parse error position so you can see what broke.

Skip conditions:
  - AWS credentials not configured
  - Bedrock access to the configured model denied
  - Running in CI without RUN_BEDROCK_TESTS=1

Run it directly:
  cd AI-DLC/backend
  RUN_BEDROCK_TESTS=1 pytest tests/test_bedrock_dev_prompt.py -s
"""
from __future__ import annotations
import json
import os
import pathlib

import pytest


# Resolve paths from this file, not cwd — tests can be run from anywhere.
TESTS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent.parent  # AI-DLC/
SAMPLE_SRC = REPO_ROOT / "sample-repo" / "src"

SKIP_REASON = (
    "Set RUN_BEDROCK_TESTS=1 to run this integration test. "
    "Requires AWS credentials with Bedrock access to Claude Sonnet 4.5."
)


requires_bedrock = pytest.mark.skipif(
    os.getenv("RUN_BEDROCK_TESTS") != "1",
    reason=SKIP_REASON,
)


def _build_dev_prompt(title: str, task_title: str, task_desc: str) -> str:
    """Exact prompt template from agentcore_client._invoke_demo_streaming."""
    existing_html_path = SAMPLE_SRC / "templates" / "index.html"
    existing_models_path = SAMPLE_SRC / "models.py"

    existing_html = existing_html_path.read_text()[:20000] if existing_html_path.exists() else ""
    existing_models = existing_models_path.read_text()[:8000] if existing_models_path.exists() else ""

    return (
        f"You are a senior full-stack developer. Implement ONE specific task for a Travel Destinations app.\n\n"
        f"Overall Requirement: {title}\n"
        f"Current Task: {task_title}\nTask Details: {task_desc}\n\n"
        f"The app is FastAPI + SQLAlchemy + SQLite. The storefront UI is in src/templates/index.html.\n\n"
        f"Existing models (src/models.py):\n{existing_models}\n\n"
        f"Existing HTML (src/templates/index.html):\n{existing_html}\n\n"
        f"IMPORTANT: Generate code changes for THIS TASK ONLY.\n"
        f"- If it's a backend task: create/modify a route file in src/routes/\n"
        f"- If it's a frontend/UI task: provide the updated src/templates/index.html (COMPLETE file)\n"
        f"- If this task is about testing, validation, or review (not code): return empty files array\n"
        f"- The HTML file must be COMPLETE (not a fragment) — include the full page.\n"
        f"- CRITICAL: All string values in JSON must have quotes and newlines properly escaped.\n"
        f"- Use \\n for newlines inside JSON strings, and \\\" for quotes inside strings.\n\n"
        f"Return ONLY valid JSON:\n"
        f'{{"files": [{{"path":"src/...","content":"...code...","language":"python|html"}}], '
        f'"summary": "What was implemented for this task"}}\n'
        f'If no code changes needed, return: {{"files": [], "summary": "No code changes — task is validation/testing only"}}'
    )


def _call_bedrock(prompt: str) -> str:
    """Call via the real backend client so the test always tracks backend behaviour.

    Using the production method means changes to maxTokens, timeouts, retries,
    or model ID in the backend are automatically reflected here — avoiding the
    drift that caused an earlier version of this test to stay pinned to
    maxTokens=4096 after the backend was raised to 16384.
    """
    import asyncio
    from app.agentcore_client import AgentCoreClient

    client = AgentCoreClient()
    return asyncio.new_event_loop().run_until_complete(client._call_bedrock(prompt))


def _strip_fences(text: str) -> str:
    """Same fence-stripping the backend parser does."""
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]
    return text.strip()


def _diagnose_parse_failure(raw: str, err: json.JSONDecodeError) -> str:
    """Return a human-readable diagnosis pointing at the failure position."""
    lo = max(0, err.pos - 120)
    hi = min(len(raw), err.pos + 120)
    before = raw[lo:err.pos]
    after = raw[err.pos:hi]
    return (
        f"JSONDecodeError at pos {err.pos} (line {err.lineno}, col {err.colno}): {err.msg}\n"
        f"Response length: {len(raw)}\n"
        f"--- 120 chars before failure ---\n{before!r}\n"
        f"--- 120 chars at/after failure ---\n{after!r}"
    )


def _dump_artifact(name: str, content: str) -> pathlib.Path:
    """Write raw response to a diagnostic artifact so it can be inspected later."""
    out_dir = TESTS_DIR / "_artifacts"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / name
    path.write_text(content)
    return path


@requires_bedrock
def test_price_range_slider_dev_prompt_returns_parseable_json(capsys):
    """The exact failing scenario the user hit in the UI.

    Requirement: 'Add Price Range Slider Filter' (UI-only, modifies index.html).
    Expected: a JSON object with `files` containing at least one file with real content.
    Observed in UI: empty files list + 'Code generated (JSON parse recovered)' summary.
    """
    prompt = _build_dev_prompt(
        title="Add Price Range Slider Filter",
        task_title="Add price range slider UI elements to filters section",
        task_desc=(
            "Add two range inputs (min and max) displayed as a slider bar below the "
            "filters, with labels showing current values like '$800 — $5,000'. "
            "Destinations filter in real-time as slider values change. "
            "Works in combination with the active region filter and search."
        ),
    )

    raw = _call_bedrock(prompt)
    artifact = _dump_artifact("price_range_slider_raw.txt", raw)
    print(f"\nRaw response written to: {artifact}")
    print(f"Response length: {len(raw)} chars")

    # Phase 1: strip fences and try direct parse (same as backend)
    stripped = _strip_fences(raw)

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as e:
        diag = _diagnose_parse_failure(stripped, e)
        _dump_artifact("price_range_slider_parse_error.txt", diag)
        pytest.fail(
            f"Bedrock response did not parse as JSON — this is the bug the UI hit.\n\n{diag}"
        )

    # Phase 2: structural assertions that match what write_files expects
    assert isinstance(parsed, dict), f"Expected dict, got {type(parsed).__name__}"
    assert "files" in parsed, f"Missing 'files' key. Keys: {list(parsed.keys())}"
    assert isinstance(parsed["files"], list), f"'files' must be a list, got {type(parsed['files']).__name__}"

    files = parsed["files"]
    assert len(files) > 0, (
        "Model returned empty files list for a code task. "
        f"Summary was: {parsed.get('summary', '<none>')}"
    )

    for f in files:
        assert "path" in f, f"File missing 'path': {f}"
        assert "content" in f, f"File missing 'content': {f.get('path')}"
        assert "language" in f, f"File missing 'language': {f.get('path')}"
        assert len(f["content"]) > 100, (
            f"File {f['path']} content is suspiciously short "
            f"({len(f['content'])} chars) — likely truncated or a stub."
        )

    # Phase 3: smell-check — a UI-only task should touch index.html, not invent routes
    paths = [f["path"] for f in files]
    assert any("index.html" in p for p in paths), (
        f"Price slider is a UI-only task — expected index.html in output. Got: {paths}"
    )

    # Phase 4: the generated HTML should actually contain a range input
    html_file = next(f for f in files if "index.html" in f["path"])
    content = html_file["content"]
    assert 'type="range"' in content or "type='range'" in content, (
        "Generated index.html does not contain an <input type='range'> element — "
        "the model did not actually implement the requirement."
    )


def test_parser_recovers_silently_on_bad_json():
    """Unit test (no Bedrock): proves the backend parser silently swallows bad JSON.

    This is what makes the failure invisible in the UI — the parser returns
    a valid-looking dict with files=[] instead of raising.
    """
    # Simulate Bedrock returning JSON where the content field has an unescaped quote
    # mid-HTML. This mirrors the real failure mode.
    broken = '{"files": [{"path": "src/templates/index.html", "content": "<div class="card">oops</div>", "language": "html"}], "summary": "x"}'

    from app.agentcore_client import AgentCoreClient

    client = AgentCoreClient()
    result = client._parse_json_response(broken)

    # Document the current (buggy) behaviour: empty files + magic-string summary
    assert result == {"files": [], "summary": "Code generated (JSON parse recovered)"}, (
        f"Parser behaviour changed — expected the silent fallback, got: {result}"
    )
