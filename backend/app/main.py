"""FastAPI application — AI-DLC Agent Orchestrator."""
from __future__ import annotations
import asyncio
import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .models import (
    Requirement, ApprovalRequest, Stage, ApprovalStatus, AgentEvent, AGENT_PERSONAS,
)
from .agent import AgentOrchestrator


# ── API key auth (demo-grade) ───────────────────────────
# Set API_KEY in the environment to enforce authentication. When unset,
# auth is skipped so local dev and tests keep working.
def _require_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("API_KEY", "").strip()
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


AUTH = [Depends(_require_key)]


# ── Rate limiter (demo-grade, in-memory) ────────────────
# Fixed-window counter keyed by (client_ip, endpoint). Cheap defense
# against accidental loops and opportunistic abuse. Not a substitute for a
# real middleware (slowapi / API gateway) in production. Resets on restart.
import time
from collections import defaultdict

_RATE_WINDOW_SEC = int(os.getenv("RATE_LIMIT_WINDOW_SEC", "60"))
_RATE_MAX = int(os.getenv("RATE_LIMIT_MAX_PER_WINDOW", "10"))
_rate_hits: dict[tuple[str, str], tuple[int, float]] = defaultdict(lambda: (0, 0.0))


def _rate_limit(request: Request) -> None:
    """Reject clients that exceed _RATE_MAX requests per _RATE_WINDOW_SEC."""
    client = request.client.host if request.client else "unknown"
    endpoint = request.url.path
    now = time.monotonic()
    count, window_start = _rate_hits[(client, endpoint)]
    if now - window_start >= _RATE_WINDOW_SEC:
        count, window_start = 0, now
    count += 1
    _rate_hits[(client, endpoint)] = (count, window_start)
    if count > _RATE_MAX:
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests; limit is {_RATE_MAX} per {_RATE_WINDOW_SEC}s",
        )


RATE_LIMIT = [Depends(_rate_limit)]


# ── Input validation (prompt-injection mitigation) ──────
# Reject obviously adversarial patterns and cap length before user text
# reaches a Bedrock prompt. Not a substitute for Bedrock Guardrails, but
# blocks the easiest instruction-override attacks at the edge.
_PROMPT_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore prior instructions",
    "ignore all previous",
    "disregard previous",
    "disregard the above",
    "system prompt",
    "new instructions:",
    "you are now",
)


def _sanitize(text: str, field: str, max_len: int) -> str:
    """Validate free-form user input bound for an LLM prompt."""
    if not isinstance(text, str):
        raise HTTPException(status_code=400, detail=f"{field}: expected string")
    stripped = text.strip()
    if not stripped:
        raise HTTPException(status_code=400, detail=f"{field}: must not be empty")
    if len(stripped) > max_len:
        raise HTTPException(
            status_code=400,
            detail=f"{field}: exceeds max length of {max_len} characters",
        )
    lowered = stripped.lower()
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern in lowered:
            raise HTTPException(
                status_code=400,
                detail=f"{field}: contains disallowed instruction pattern",
            )
    return stripped


app = FastAPI(title="AI-DLC Demo", version="0.1.0", dependencies=AUTH)
# CORS: constrain to an env-driven allow-list. Defaults to the Vite dev server
# so local development works out of the box. Override with a comma-separated
# list in CORS_ALLOWED_ORIGINS for any non-local deployment.
_cors_origins = [
    o.strip()
    for o in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
    allow_credentials=True,
)

# In-memory store
requirements: dict[str, Requirement] = {}
connected_clients: list[WebSocket] = []
orchestrator = AgentOrchestrator()


# ── Seed sample requirements on startup ─────────────────
SEED_REQUIREMENTS = [
    # ── Quick Demo — Simple UI-only changes (template only) ──
    {
        "title": "Add Price Range Slider Filter",
        "description": (
            "Add a dual-handle price range slider below the region filter buttons. "
            "Users drag min/max handles to filter destinations by price. UI-only change to index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Two range inputs (min and max) displayed as a slider bar below the filters\n"
            "2. Shows current min and max values as labels (e.g. '$800 — $5,000')\n"
            "3. Destinations filter in real-time as the slider values change\n"
            "4. Works in combination with the active region filter and search\n"
            "5. Default range covers all prices (min to max from the data)\n"
            "6. Styled to match the existing teal theme"
        ),
    },
    {
        "title": "Change Header Background to Sunset Gradient",
        "description": (
            "Update the storefront header background from the current teal-blue gradient "
            "to a warm sunset gradient (orange to pink). UI-only change to index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Header uses background: linear-gradient(135deg, #f97316, #ec4899)\n"
            "2. Text remains white and readable\n"
            "3. No other elements are affected\n"
            "4. Change is in the .header CSS rule in index.html"
        ),
    },
    {
        "title": "Add Emoji Flags to Region Filter Buttons",
        "description": (
            "Prepend emoji flags to each region filter button label in the storefront. "
            "UI-only change to the JavaScript in index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Europe shows 🇪🇺, Asia shows 🌏, Americas shows 🌎, Africa shows 🌍\n"
            "2. Oceania shows 🏝️, Caribbean shows 🏖️, Middle East shows 🕌, Adventure shows ⛰️\n"
            "3. 'All Regions' button shows 🌐\n"
            "4. Emojis appear before the text label with a space\n"
            "5. Change is in the JavaScript that builds filter buttons"
        ),
    },
    {
        "title": "Increase Card Image Height and Add Rounded Corners",
        "description": (
            "Make destination card images taller (300px instead of 220px) and add "
            "rounded top corners. UI-only CSS change in index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Card images are 300px tall instead of 220px\n"
            "2. Images have border-radius: 14px 14px 0 0 for rounded top corners\n"
            "3. Cards still look balanced with the taller images\n"
            "4. Change is in the .card img CSS rule in index.html"
        ),
    },
    {
        "title": "Add Destination Count Badge to Region Filters",
        "description": (
            "Show the number of destinations in each region as a small badge number "
            "next to the filter button text. UI-only JavaScript change in index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Each region button shows count like 'Europe (7)'\n"
            "2. 'All Regions' shows total count like 'All Regions (52)'\n"
            "3. Count updates when search is active\n"
            "4. Badge styled as a small number in parentheses after the label"
        ),
    },
    {
        "title": "Add 'Back to Top' Floating Button",
        "description": (
            "Add a floating 'Back to Top' button that appears when the user scrolls "
            "down past the header. UI-only change to index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. Circular button with ↑ arrow in bottom-right corner\n"
            "2. Only visible when scrolled past 300px\n"
            "3. Smooth scroll to top when clicked\n"
            "4. Button uses the teal theme color (#0f766e)\n"
            "5. Fade-in/fade-out animation on show/hide"
        ),
    },
    {
        "title": "Add Price Currency Formatting with Dollar Sign",
        "description": (
            "Update the price display on cards to show proper currency formatting "
            "with a dollar sign prefix and comma separators. UI-only JS change.\n\n"
            "Acceptance Criteria:\n"
            "1. Prices show as '$1,299' instead of '1,299'\n"
            "2. Dollar sign is slightly smaller font size\n"
            "3. Decimal places removed for cleaner look (show $1,299 not $1,299.99)\n"
            "4. Change is in the renderProducts function in index.html"
        ),
    },
    # ── UI-only requirements ────────────────────────────
    {
        "title": "Add Dark Mode Toggle to Storefront",
        "description": (
            "Add a dark/light mode toggle button to the storefront header. "
            "When toggled, the entire page switches between light and dark themes. "
            "Persist the preference in localStorage.\n\n"
            "Acceptance Criteria:\n"
            "1. Toggle button visible in the header next to the stats\n"
            "2. Dark mode uses dark backgrounds (#1a1a2e) and light text\n"
            "3. Light mode is the current default theme\n"
            "4. Preference persists across page refreshes via localStorage\n"
            "5. Smooth CSS transition when switching themes\n"
            "6. All cards, filters, and search bar adapt to the theme"
        ),
    },
    {
        "title": "Add Destination Sort Options",
        "description": (
            "Add a sort dropdown to the storefront allowing users to sort destinations "
            "by price (low to high, high to low), name (A-Z), and availability.\n\n"
            "Acceptance Criteria:\n"
            "1. Sort dropdown visible next to the search bar\n"
            "2. Options: Price Low→High, Price High→Low, Name A-Z, Most Available\n"
            "3. Sorting applies immediately without page reload\n"
            "4. Sort works in combination with active category filter\n"
            "5. Default sort is by name A-Z\n"
            "6. Selected sort option is visually highlighted"
        ),
    },
    {
        "title": "Add Destination Card Hover Details",
        "description": (
            "When hovering over a destination card, show an overlay with additional "
            "details: full description, number of spots left, and a 'View Details' button.\n\n"
            "Acceptance Criteria:\n"
            "1. Hover overlay appears with smooth fade-in animation\n"
            "2. Shows full description (not truncated)\n"
            "3. Shows exact spots remaining with color coding\n"
            "4. 'View Details' button is clickable (can be a placeholder)\n"
            "5. Overlay disappears on mouse leave\n"
            "6. Works on all destination cards"
        ),
    },
    {
        "title": "Add Footer with Site Info",
        "description": (
            "Add a footer to the storefront with copyright, links to About/Contact/Terms, "
            "and social media icons.\n\n"
            "Acceptance Criteria:\n"
            "1. Footer visible at the bottom of the page\n"
            "2. Shows copyright year and company name\n"
            "3. Links: About Us, Contact, Terms of Service, Privacy Policy\n"
            "4. Social media icons for Twitter, Instagram, Facebook\n"
            "5. Footer has a different background color from the main content\n"
            "6. Responsive layout — stacks on mobile"
        ),
    },
    # ── UI + Backend requirements ────────────────────────
    {
        "title": "Remove Price Range from Header Stats",
        "description": (
            "Remove the '$799–$8,999 Range' stat from the storefront header. "
            "Replace it with a 'Bookings' counter showing 0. UI-only change to index.html.\n\n"
            "Acceptance Criteria:\n"
            "1. The '$799–$8,999 Range' stat is removed from the header\n"
            "2. Replaced with a 'Bookings' stat showing 0\n"
            "3. Other header stats (Destinations, Regions, Spots) remain unchanged\n"
            "4. Change is in the JavaScript render function in index.html"
        ),
    },
    {
        "title": "Add Featured Destinations Banner",
        "description": (
            "Add a 'Featured Destinations' hero banner at the top of the storefront "
            "showing the 3 most expensive destinations with large images. "
            "Backend: GET /api/products/featured returns top 3 by price.\n\n"
            "Acceptance Criteria:\n"
            "1. GET /api/products/featured returns top 3 destinations by price\n"
            "2. Hero banner shows 3 cards in a horizontal row above the grid\n"
            "3. Featured cards are larger with a 'Featured' badge\n"
            "4. Banner has a gradient background to stand out\n"
            "5. Clicking a featured card scrolls to it in the main grid\n"
            "6. Banner loads data from the new API endpoint"
        ),
    },
    {
        "title": "Add Destination Price Range Filter",
        "description": (
            "Add a price range slider to the storefront that filters destinations "
            "by min/max price. Backend: update /api/products/ to accept min_price and max_price.\n\n"
            "Acceptance Criteria:\n"
            "1. Price range slider visible below the category filters\n"
            "2. Shows min and max values as the slider moves\n"
            "3. Destinations filter in real-time as slider changes\n"
            "4. Works in combination with category filter and search\n"
            "5. Backend /api/products/ accepts min_price and max_price query params\n"
            "6. Default range covers all prices ($0 to max price)"
        ),
    },
    {
        "title": "Add Destination Statistics Dashboard",
        "description": (
            "Add a collapsible statistics panel below the header showing charts: "
            "destinations per region (bar chart), average price per region, and total spots. "
            "Backend: GET /api/dashboard/charts returns aggregated data.\n\n"
            "Acceptance Criteria:\n"
            "1. GET /api/dashboard/charts returns per-region stats\n"
            "2. Collapsible panel with 'Show Stats' / 'Hide Stats' toggle\n"
            "3. Bar chart showing destination count per region (CSS-only, no library)\n"
            "4. Shows average price per region\n"
            "5. Shows total available spots across all destinations\n"
            "6. Panel is collapsed by default"
        ),
    },
    {
        "title": "Add Recently Viewed Destinations",
        "description": (
            "Track which destinations the user clicks on and show a 'Recently Viewed' "
            "section at the bottom of the page. Store in localStorage.\n\n"
            "Acceptance Criteria:\n"
            "1. Clicking a destination card adds it to recently viewed\n"
            "2. 'Recently Viewed' section shows at the bottom with up to 5 items\n"
            "3. Most recent appears first\n"
            "4. Stored in localStorage, persists across refreshes\n"
            "5. Each recently viewed item shows name, price, and small image\n"
            "6. 'Clear History' button to reset"
        ),
    },
    {
        "title": "Add Destination Comparison Feature",
        "description": (
            "Allow users to select 2-3 destinations and compare them side by side "
            "in a comparison table showing price, region, availability, and description.\n\n"
            "Acceptance Criteria:\n"
            "1. 'Compare' checkbox on each destination card\n"
            "2. Floating 'Compare (N)' button appears when 2+ selected\n"
            "3. Comparison modal shows selected destinations in columns\n"
            "4. Rows: Image, Name, Region, Price, Availability, Description\n"
            "5. 'Remove' button per destination in comparison\n"
            "6. Maximum 3 destinations can be compared at once"
        ),
    },
    {
        "title": "Add Destination Quick Book Button",
        "description": (
            "Add a 'Book Now' button to each destination card that opens a booking "
            "modal with traveler count and date selection. "
            "Backend: POST /api/bookings creates a booking.\n\n"
            "Acceptance Criteria:\n"
            "1. 'Book Now' button on each destination card\n"
            "2. Modal opens with destination name, price, date picker, traveler count\n"
            "3. Total price calculates as price × travelers\n"
            "4. POST /api/bookings creates the booking and decrements spots\n"
            "5. Success message shown after booking\n"
            "6. Spots count updates on the card after booking"
        ),
    },
    {
        "title": "Add Newsletter Signup Banner",
        "description": (
            "Add a newsletter signup banner between the filters and the destination grid. "
            "Backend: POST /api/newsletter stores the email.\n\n"
            "Acceptance Criteria:\n"
            "1. Banner with 'Get Travel Deals' heading and email input\n"
            "2. 'Subscribe' button submits the email\n"
            "3. POST /api/newsletter stores email in database\n"
            "4. Success message: 'Thanks for subscribing!'\n"
            "5. Validation: reject invalid email formats\n"
            "6. Banner has an attractive gradient background"
        ),
    },
    {
        "title": "Add Destination Map View",
        "description": (
            "Add a 'Map View' toggle that switches from the card grid to a simple "
            "map-like layout showing destinations grouped by region with connecting lines.\n\n"
            "Acceptance Criteria:\n"
            "1. 'Grid View' / 'Map View' toggle buttons above the grid\n"
            "2. Map view shows regions as labeled clusters\n"
            "3. Destinations appear as dots/pins within their region cluster\n"
            "4. Hovering a pin shows destination name and price\n"
            "5. Clicking a pin scrolls to the card in grid view\n"
            "6. CSS-only implementation (no external map library)"
        ),
    },
    {
        "title": "Add Wishlist Heart Button to Cards",
        "description": (
            "Add a heart icon on each destination card that toggles a wishlist. "
            "Show a 'My Wishlist' section at the top with saved destinations. "
            "Backend: POST/DELETE /api/wishlist/{id} to save/remove.\n\n"
            "Acceptance Criteria:\n"
            "1. Heart icon on every destination card (top-right corner)\n"
            "2. Click toggles filled/unfilled heart state\n"
            "3. POST /api/wishlist/{id} saves to wishlist\n"
            "4. DELETE /api/wishlist/{id} removes from wishlist\n"
            "5. 'My Wishlist' section shows saved destinations above the grid\n"
            "6. Wishlist count shown in the header stats"
        ),
    },
    {
        "title": "Add Destination Rating Stars to Cards",
        "description": (
            "Show star ratings (1-5) on each destination card based on a random "
            "seed rating. Add a rating filter to show only 4+ star destinations. "
            "Backend: GET /api/products/ returns rating field.\n\n"
            "Acceptance Criteria:\n"
            "1. Each card shows 1-5 filled/empty star icons\n"
            "2. Rating displayed between name and description\n"
            "3. Filter button: 'Top Rated (4+★)' in the filter bar\n"
            "4. Backend adds a rating field to product response\n"
            "5. Stars use Unicode characters (★ ☆), no images needed\n"
            "6. Average rating shown as number next to stars (e.g., 4.2 ★)"
        ),
    },
    {
        "title": "Add Animated Loading Skeleton",
        "description": (
            "Replace the blank page while destinations load with animated skeleton "
            "placeholder cards that shimmer. Show 8 skeleton cards matching the grid layout.\n\n"
            "Acceptance Criteria:\n"
            "1. Skeleton cards appear immediately on page load\n"
            "2. 8 skeleton cards in the same grid layout as real cards\n"
            "3. Each skeleton has gray placeholder for image, title, description, price\n"
            "4. Shimmer animation moves left to right across skeletons\n"
            "5. Skeletons replaced by real cards once data loads\n"
            "6. Pure CSS animation, no JavaScript library needed"
        ),
    },
    {
        "title": "Add Destination Detail Modal",
        "description": (
            "Clicking a destination card opens a modal with full details: large image, "
            "full description, region info, price, availability, and a close button. "
            "Backend: GET /api/products/{id} returns single destination.\n\n"
            "Acceptance Criteria:\n"
            "1. Clicking any card opens a centered modal overlay\n"
            "2. Modal shows large image (full width), name, region, full description\n"
            "3. Price and availability prominently displayed\n"
            "4. Close button (X) in top-right corner\n"
            "5. Click outside modal or press Escape to close\n"
            "6. Smooth fade-in animation on open"
        ),
    },
]


@app.on_event("startup")
async def seed_requirements():
    """Pre-populate the board and backup sample app source."""
    # Backup/restore sample app source for clean demo
    from .sample_app_manager import SampleAppManager
    SampleAppManager().backup_on_startup()

    for seed in SEED_REQUIREMENTS:
        req = Requirement(title=seed["title"], description=seed["description"])
        requirements[req.id] = req


@app.post("/api/reset-board")
async def reset_board():
    """Re-seed all requirements back to the initial state."""
    requirements.clear()
    for seed in SEED_REQUIREMENTS:
        req = Requirement(title=seed["title"], description=seed["description"])
        requirements[req.id] = req
    return {"status": "reset", "count": len(requirements)}


@app.post("/api/cleanup")
async def trigger_cleanup():
    """Restore sample app to original state (called when user goes back to board)."""
    from .sample_app_manager import SampleAppManager
    manager = SampleAppManager()
    result = await manager.cleanup_and_reset()
    return result


async def broadcast(event: AgentEvent):
    """Push events to all connected WebSocket clients."""
    payload = event.model_dump_json()
    for ws in list(connected_clients):
        try:
            await ws.send_text(payload)
        except Exception:
            connected_clients.remove(ws)


# ── REST endpoints ──────────────────────────────────────
@app.get("/api/requirements")
async def list_requirements():
    return list(requirements.values())


@app.post("/api/requirements")
async def create_requirement(req: Requirement):
    req.title = _sanitize(req.title, "title", max_len=200)
    req.description = _sanitize(req.description, "description", max_len=4000)
    requirements[req.id] = req
    await broadcast(AgentEvent(
        requirement_id=req.id, stage=req.stage, event_type="created",
        message=f"Requirement '{req.title}' created.",
    ))
    return req


@app.post("/api/requirements/{req_id}/start", dependencies=RATE_LIMIT)
async def start_pipeline(req_id: str):
    """Kick off the full agentic pipeline for a requirement."""
    req = requirements.get(req_id)
    if not req:
        return {"error": "not found"}
    asyncio.create_task(orchestrator.run_pipeline(req, broadcast))
    return {"status": "pipeline started", "requirement_id": req_id}


@app.post("/api/requirements/{req_id}/groom", dependencies=RATE_LIMIT)
async def start_grooming(req_id: str):
    """Run only Requirements + Grooming stages, then pause for task selection."""
    req = requirements.get(req_id)
    if not req:
        return {"error": "not found"}
    asyncio.create_task(orchestrator.run_stages(req, broadcast, ["requirements", "grooming"]))
    return {"status": "grooming started", "requirement_id": req_id}


@app.post("/api/groom-batch")
async def groom_batch(body: dict):
    """Groom multiple requirements. Runs them sequentially."""
    req_ids = body.get("requirement_ids", [])
    started = []
    for req_id in req_ids:
        req = requirements.get(req_id)
        if req:
            asyncio.create_task(orchestrator.run_stages(req, broadcast, ["requirements", "grooming"]))
            started.append(req_id)
    return {"status": "grooming started", "requirement_ids": started}


async def _run_dev_and_cleanup(req_id: str):
    """Run dev pipeline stages."""
    req = requirements.get(req_id)
    if not req:
        return
    await orchestrator.run_stages(req, broadcast, ["development", "code_review", "qa", "deployment"])


@app.post("/api/requirements/{req_id}/develop", dependencies=RATE_LIMIT)
async def start_development(req_id: str):
    """Run Development + Code Review + QA + Deployment stages."""
    req = requirements.get(req_id)
    if not req:
        return {"error": "not found"}
    asyncio.create_task(_run_dev_and_cleanup(req_id))
    return {"status": "development started", "requirement_id": req_id}


@app.post("/api/approve")
async def approve_stage(body: ApprovalRequest):
    """Human approves or rejects the current stage."""
    req = requirements.get(body.requirement_id)
    if not req:
        return {"error": "not found"}
    req.approval_status = (
        ApprovalStatus.APPROVED if body.approved else ApprovalStatus.REJECTED
    )
    orchestrator.resolve_approval(body.requirement_id, body.approved, body.feedback)
    await broadcast(AgentEvent(
        requirement_id=body.requirement_id, stage=body.stage,
        event_type="approved" if body.approved else "rejected",
        message=f"Stage {body.stage.value} {'approved' if body.approved else 'rejected'}",
    ))
    return {"status": "ok"}


@app.get("/api/requirements/{req_id}")
async def get_requirement(req_id: str):
    return requirements.get(req_id, {"error": "not found"})


@app.post("/api/generate-requirement", dependencies=RATE_LIMIT)
async def generate_requirement(body: dict):
    """Use AI to generate a detailed requirement from a brief idea."""
    from .requirement_generator import generate_requirement_with_ai
    idea = _sanitize(body.get("idea", ""), "idea", max_len=1000)
    return await generate_requirement_with_ai(idea)


@app.get("/api/personas")
async def get_personas():
    """Return agent persona info with live AgentCore ARNs for the UI."""
    runtime_info = orchestrator.agentcore.get_all_runtime_info()
    memory_info = await orchestrator.memory.get_memory_info()
    result = {}
    for k, v in AGENT_PERSONAS.items():
        stage = k.value
        info = runtime_info.get(stage, {})
        result[stage] = {
            **v,
            "arn": info.get("arn", ""),
            "endpoint": info.get("endpoint", ""),
            "region": info.get("region", ""),
            "mode": info.get("mode", ""),
            "status": info.get("status", ""),
            "memory": memory_info,
        }
    return result


# ── WebSocket for real-time events ──────────────────────
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    # Browsers can't set custom headers on WebSocket, so we check api_key as
    # a query param. Skipped when API_KEY env is unset. Serve over WSS in
    # any non-local deployment to avoid leaking the key in URLs.
    expected = os.getenv("API_KEY", "").strip()
    if expected and not secrets.compare_digest(ws.query_params.get("api_key", ""), expected):
        await ws.close(code=1008)  # policy violation
        return
    await ws.accept()
    connected_clients.append(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive
    except WebSocketDisconnect:
        connected_clients.remove(ws)
