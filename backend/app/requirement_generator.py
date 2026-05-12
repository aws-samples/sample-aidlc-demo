"""AI-powered requirement generator — aligned with Travel Destinations system."""
from __future__ import annotations
import asyncio
import json
import os
import random


def _guardrail_kwargs() -> dict:
    """Attach Bedrock Guardrails to Converse calls when configured.

    Set BEDROCK_GUARDRAIL_ID (and optionally BEDROCK_GUARDRAIL_VERSION) to
    enforce a guardrail. Unset → no-op, same behavior as before.
    """
    gid = os.getenv("BEDROCK_GUARDRAIL_ID", "").strip()
    if not gid:
        return {}
    return {
        "guardrailConfig": {
            "guardrailIdentifier": gid,
            "guardrailVersion": os.getenv("BEDROCK_GUARDRAIL_VERSION", "DRAFT"),
            "trace": "enabled",
        }
    }


SAMPLE_REQUIREMENTS = [
    {
        "title": "Trip Booking & Itinerary Builder",
        "description": "Allow travelers to book destinations with dates, travelers count, and multi-stop itineraries with auto-calculated pricing.",
        "acceptance_criteria": [
            "POST /api/bookings creates booking with destination, dates, travelers",
            "Multi-stop itineraries support multiple destinations per trip",
            "Total price = destination price × travelers × duration multiplier",
            "Booking confirmation email with itinerary PDF",
            "Available spots decrease on confirmed booking",
            "GET /api/bookings/{id} returns full itinerary with pricing breakdown",
        ],
    },
    {
        "title": "Traveler Reviews & Photo Uploads",
        "description": "Let travelers leave star ratings, written reviews, and upload photos for destinations they've visited.",
        "acceptance_criteria": [
            "POST /api/destinations/{id}/reviews with rating, text, and photos",
            "Only travelers with completed bookings can review",
            "Paginated reviews sorted by date on destination pages",
            "Destination cards show average_rating and review_count",
            "Up to 5 photos per review with thumbnail generation",
            "Helpful vote count on each review",
        ],
    },
    {
        "title": "Destination Search with Autocomplete",
        "description": "Full-text search across destinations with autocomplete, typo tolerance, and filters for region, price, season.",
        "acceptance_criteria": [
            "GET /api/search?q=beach returns ranked results within 200ms",
            "Autocomplete suggestions after 2 characters",
            "Filter by region, price range, availability, best season",
            "Typo-tolerant: 'pars' finds 'Paris'",
            "Highlighted matching text in results",
            "Popular searches tracked for analytics",
        ],
    },
    {
        "title": "Travel Wishlist & Trip Sharing",
        "description": "Save destinations to a wishlist, organize into planned trips, and share with travel companions via link.",
        "acceptance_criteria": [
            "POST /api/wishlist/{destination_id} saves to wishlist",
            "GET /api/wishlist returns saved destinations with current prices",
            "POST /api/trips groups wishlist items into named trips",
            "Shareable link lets companions view and add destinations",
            "Price drop alert when wishlisted destination drops >15%",
            "Heart icon on every destination card for quick save",
        ],
    },
    {
        "title": "Dynamic Pricing & Seasonal Rates",
        "description": "Adjust prices based on season, demand, and advance booking. Show price calendars for cheapest dates.",
        "acceptance_criteria": [
            "GET /api/destinations/{id}/pricing?month=6 returns daily prices",
            "Peak season adds 30% surcharge (Dec-Feb tropics, Jun-Aug Europe)",
            "Early bird: 15% off for bookings 90+ days in advance",
            "Last-minute deals: 20% off within 14 days",
            "Price calendar shows cheapest dates in green",
            "Price history chart for last 12 months",
        ],
    },
    {
        "title": "Traveler Authentication & Profiles",
        "description": "JWT auth with registration, login, password reset, and profiles showing booking history and travel preferences.",
        "acceptance_criteria": [
            "POST /api/auth/register creates account with email/password",
            "POST /api/auth/login returns JWT (24hr) and refresh token",
            "Password reset via email link",
            "GET /api/profile returns bookings, reviews, and preferences",
            "Preferences: budget range, preferred regions, travel style",
            "Rate limiting: 5 failed logins per minute per IP",
        ],
    },
    {
        "title": "Payment Processing with Stripe",
        "description": "Stripe integration for booking payments with cards, Apple Pay, installment plans, and cancellation refunds.",
        "acceptance_criteria": [
            "POST /api/checkout creates Stripe PaymentIntent",
            "Webhook handles succeeded and failed events",
            "Booking auto-confirms on successful payment",
            "Installment option: 3 monthly payments for trips >$2000",
            "Full refund if cancelled 30+ days before, 50% if 14-30 days",
            "All payment events logged for audit",
        ],
    },
    {
        "title": "Destination Recommendations",
        "description": "Recommend similar destinations, 'also booked' suggestions, and personalized picks based on travel history.",
        "acceptance_criteria": [
            "GET /api/destinations/{id}/similar returns same region/price range",
            "GET /api/destinations/{id}/also-booked returns co-booked destinations",
            "GET /api/recommendations returns personalized picks",
            "Factors in preferred regions and budget from profile",
            "'You might also like' section on detail pages",
            "Click-through rate tracked for quality tuning",
        ],
    },
    {
        "title": "Travel Guides & Blog Content",
        "description": "CMS for destination guides, blog posts, and travel tips by staff and verified travelers.",
        "acceptance_criteria": [
            "POST /api/guides creates guide linked to destination",
            "Rich text with embedded photos and maps",
            "Verified travelers can submit guest posts (moderated)",
            "Sections: Best time to visit, Budget tips, Must-see spots",
            "SEO-friendly URLs like /guides/paris-in-spring",
            "GET /api/destinations/{id}/guides returns all guides",
        ],
    },
    {
        "title": "Multi-Currency Support",
        "description": "Display prices in multiple currencies with real-time exchange rates and traveler currency preferences.",
        "acceptance_criteria": [
            "GET /api/currencies returns supported currencies with rates",
            "Prices auto-convert based on selected currency",
            "Currency preference saved in traveler profile",
            "Exchange rates updated daily from reliable API",
            "Currency selector in header persists across sessions",
            "Checkout processes payment in traveler's selected currency",
        ],
    },
    {
        "title": "Booking Calendar & Availability",
        "description": "Visual calendar per destination showing availability, pricing tiers, blackout dates, and real-time spot counts.",
        "acceptance_criteria": [
            "GET /api/destinations/{id}/calendar returns daily availability",
            "Calendar: available (green), limited (yellow), sold out (red)",
            "Date range selection shows total price instantly",
            "Blackout dates shown as unavailable",
            "Minimum stay requirements enforced per destination",
            "Spots update in real-time as bookings are made",
        ],
    },
    {
        "title": "Admin Dashboard & Revenue Analytics",
        "description": "Admin dashboard with booking analytics, revenue trends, popular destinations, and traveler demographics.",
        "acceptance_criteria": [
            "GET /api/admin/analytics returns bookings, revenue, avg value",
            "Top 10 destinations by bookings and revenue",
            "Traveler demographics and repeat booking rate",
            "Revenue chart with daily/weekly/monthly toggle",
            "Regional heatmap of booking density",
            "CSV export for all reports, admin auth required",
        ],
    },
]


async def generate_requirement_with_ai(idea: str) -> dict:
    """Generate a detailed requirement from a brief idea.

    Tries Bedrock first (with timeout), falls back to smart template matching.
    """
    try:
        return await asyncio.wait_for(_generate_with_bedrock(idea), timeout=10)
    except Exception:
        pass

    return _generate_from_samples(idea)


async def _generate_with_bedrock(idea: str) -> dict:
    """Call Bedrock to generate a requirement."""
    import boto3

    region = os.getenv("AWS_REGION", "us-east-1")
    model_id = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")
    client = boto3.client("bedrock-runtime", region_name=region)

    prompt = (
        f"You are a senior product manager for a Travel Destinations Booking System "
        f"(platform with 50+ destinations across 8 regions, bookings, traveler profiles, "
        f"reviews, wishlists, payments). Given this brief idea, generate a detailed "
        f"requirement for the system.\n\n"
        f"Idea: {idea}\n\n"
        f"Return ONLY valid JSON:\n"
        f'{{\n'
        f'  "title": "Clear title (5-8 words)",\n'
        f'  "description": "2-3 sentence description",\n'
        f'  "acceptance_criteria": ["AC1", "AC2", "AC3", "AC4", "AC5", "AC6"]\n'
        f'}}\n\n'
        f"Make acceptance criteria specific with API endpoints where relevant."
    )

    response = await asyncio.to_thread(
        client.converse,
        modelId=model_id,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 1024, "temperature": 0.7},
        **_guardrail_kwargs(),
    )

    text = response["output"]["message"]["content"][0]["text"]
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]

    return json.loads(text.strip())


def _generate_from_samples(idea: str) -> dict:
    """Pick a sample requirement and customize it based on the idea."""
    idea_lower = idea.lower()

    scores = []
    for sample in SAMPLE_REQUIREMENTS:
        score = 0
        text = (sample["title"] + " " + sample["description"] + " " +
                " ".join(sample["acceptance_criteria"])).lower()
        for word in idea_lower.split():
            if len(word) > 3 and word in text:
                score += 2
            elif len(word) > 2 and word in text:
                score += 1
        scores.append(score)

    best_idx = scores.index(max(scores)) if max(scores) > 0 else random.randint(0, len(SAMPLE_REQUIREMENTS) - 1)
    sample = SAMPLE_REQUIREMENTS[best_idx]

    if len(idea) > 10:
        title = idea[:80]
    else:
        title = sample["title"]

    return {
        "title": title,
        "description": sample["description"],
        "acceptance_criteria": sample["acceptance_criteria"],
    }
