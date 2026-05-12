"""Travel Destinations Booking System — main FastAPI application."""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import pathlib

from .database import init_db, async_session
from .models import Product, Customer
from .seed_data import PRODUCTS, CUSTOMERS
from .routes import products, customers, orders, dashboard


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Drop and re-seed database on every startup for consistent demo state."""
    await init_db()
    async with async_session() as db:
        # Always clear and re-seed so seed_data.py changes take effect immediately
        from sqlalchemy import delete
        await db.execute(delete(Product))
        await db.execute(delete(Customer))
        for p in PRODUCTS:
            db.add(Product(**p))
        for c in CUSTOMERS:
            db.add(Customer(**c))
        await db.commit()
        print(f"Seeded {len(PRODUCTS)} destinations and {len(CUSTOMERS)} customers")
    yield


app = FastAPI(
    title="Travel Destinations Booking System",
    version="1.0.0",
    description="Full-featured travel booking system — the target codebase for AI-DLC demo",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip()
        for o in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:8080").split(",")
        if o.strip()
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Serve static files (images, etc.)
_static_dir = pathlib.Path(__file__).parent / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

app.include_router(products.router)
app.include_router(customers.router)
app.include_router(orders.router)
app.include_router(dashboard.router)

# Auto-discover new route modules added by AI agents.
# SECURITY: only import modules whose name matches a conservative identifier
# pattern and isn't one of the base routes. Combined with the write-path
# allow-list in backend/app/sample_app_manager.py, this keeps dynamic import
# bounded to well-formed Python module names.
import importlib
import pkgutil
import re as _re
from . import routes as _routes_pkg

_BASE_ROUTES = {"products", "customers", "orders", "dashboard", "__init__"}
_SAFE_MODULE_NAME = _re.compile(r"^[a-z][a-z0-9_]{0,63}$")

for _importer, _modname, _ispkg in pkgutil.iter_modules(_routes_pkg.__path__):
    if _modname in _BASE_ROUTES:
        continue
    if not _SAFE_MODULE_NAME.match(_modname):
        print(f"Skipping route with unsafe module name: {_modname!r}")
        continue
    try:
        _mod = importlib.import_module(f'.routes.{_modname}', package='src')
        if hasattr(_mod, 'router'):
            app.include_router(_mod.router)
            print(f"Auto-registered route: {_modname}")
    except Exception as _e:
        print(f"Failed to load route {_modname}: {_e}")


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "travel-destinations-booking"}


@app.get("/", response_class=HTMLResponse)
async def storefront():
    """Read destinations.json, inject into HTML template — zero client-side fetches."""
    from fastapi.responses import Response
    import pathlib, json

    json_path = pathlib.Path(__file__).parent / "static" / "destinations.json"
    template = pathlib.Path(__file__).parent / "templates" / "index.html"

    if not template.exists():
        return HTMLResponse("<h1>Travel Destinations</h1><p>Template not found</p>")

    html = template.read_text()

    # Inject JSON data directly into the HTML so no fetch is needed
    if json_path.exists():
        data = json_path.read_text().strip()
        html = html.replace('"%%DESTINATIONS_JSON%%"', data)

    return Response(
        content=html,
        media_type="text/html",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"},
    )
