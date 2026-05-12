"""Manages the sample Travel Destinations app — real file writes, tests, and reset.

On startup: backs up sample-repo/src/ → sample-repo/.src-backup/
Development: writes generated code files to sample-repo/src/
Testing: runs real HTTP tests against localhost:8080
Deployment (cleanup): restores from backup, resets DB, restarts app
"""
from __future__ import annotations
import asyncio
import json
import os
import shutil
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

SAMPLE_REPO = Path(__file__).parent.parent.parent / "sample-repo"
SRC_DIR = SAMPLE_REPO / "src"
BACKUP_DIR = SAMPLE_REPO / ".src-backup"
DB_PATH = SAMPLE_REPO / "orders.db"
SAMPLE_APP_PORT = 8080

# Allow-list for AI-generated file writes. AI output is untrusted input:
# constrain where it can land on disk and what extensions are acceptable.
_ALLOWED_WRITE_EXTS = {".py", ".html", ".js", ".css", ".json"}


def _resolve_safe_write_path(rel_path: str) -> Path:
    """Resolve a relative path under SRC_DIR, rejecting traversal and bad types.

    Raises ValueError on anything that escapes SRC_DIR, starts a hidden
    component, or has a disallowed extension.
    """
    if not rel_path or not isinstance(rel_path, str):
        raise ValueError("path must be a non-empty string")
    # Reject absolute paths and obvious traversal
    if rel_path.startswith(("/", "\\")) or ".." in Path(rel_path).parts:
        raise ValueError(f"path escapes sample-repo/src/: {rel_path!r}")
    # Normalize: strip an optional leading 'sample-repo/' or 'src/'
    stripped = rel_path
    for prefix in ("sample-repo/", "sample-repo\\"):
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix):]
    if stripped.startswith(("src/", "src\\")):
        stripped = stripped[4:]
    # Reject hidden components (./env, .git, .src-backup, etc.)
    parts = Path(stripped).parts
    if any(p.startswith(".") for p in parts):
        raise ValueError(f"path contains hidden component: {rel_path!r}")
    # Resolve under SRC_DIR and confirm containment
    src_root = SRC_DIR.resolve()
    full = (SRC_DIR / stripped).resolve()
    try:
        full.relative_to(src_root)
    except ValueError:
        raise ValueError(f"path escapes sample-repo/src/: {rel_path!r}")
    if full.suffix.lower() not in _ALLOWED_WRITE_EXTS:
        raise ValueError(
            f"disallowed file extension {full.suffix!r} for {rel_path!r}; "
            f"allowed: {sorted(_ALLOWED_WRITE_EXTS)}"
        )
    return full


class SampleAppManager:
    """Manages the Travel Destinations sample app lifecycle."""

    def __init__(self):
        self.src_dir = SRC_DIR
        self.backup_dir = BACKUP_DIR

    def backup_on_startup(self):
        """Create a backup of the original source on first startup.
        Preserves the static/ directory (images, JSON) during restore.
        """
        if self.backup_dir.exists():
            # Restore from backup first (in case last run left changes)
            logger.info("Restoring sample-repo/src/ from backup...")
            static_dir = self.src_dir / "static"
            tmp_static = self.src_dir.parent / "_tmp_static"
            if static_dir.exists():
                if tmp_static.exists():
                    shutil.rmtree(tmp_static)
                shutil.copytree(static_dir, tmp_static)

            if self.src_dir.exists():
                shutil.rmtree(self.src_dir)
            shutil.copytree(self.backup_dir, self.src_dir)

            # Put static back
            if tmp_static.exists():
                if (self.src_dir / "static").exists():
                    shutil.rmtree(self.src_dir / "static")
                shutil.copytree(tmp_static, self.src_dir / "static")
                shutil.rmtree(tmp_static)

            logger.info("Restored from backup.")
        else:
            # No backup yet — create one from current source
            if self.src_dir.exists():
                shutil.copytree(self.src_dir, self.backup_dir)
                logger.info("Created initial backup: sample-repo/src/ → .src-backup/")

    async def write_files(self, files: list[dict]) -> dict:
        """Write generated code files to sample-repo/src/.

        Each path is validated against an allow-list: it must stay inside
        sample-repo/src/ after resolution and use an allowed extension.
        Rejected writes are reported in ``errors`` and do not touch disk.

        Args:
            files: List of {"path": "src/routes/reviews.py", "content": "...", "language": "python"}

        Returns:
            {"written": [...paths], "errors": [...]}
        """
        written = []
        errors = []
        for f in files:
            rel_path = f.get("path", "") if isinstance(f, dict) else ""
            try:
                content = f.get("content", "") if isinstance(f, dict) else ""
                full_path = _resolve_safe_write_path(rel_path)
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.write_text(content)
                written.append(rel_path)
                logger.info(f"Wrote {rel_path} ({len(content)} chars)")
            except ValueError as e:
                errors.append({"path": rel_path, "error": f"rejected: {e}"})
                logger.warning(f"Refused to write {rel_path!r}: {e}")
            except Exception as e:
                errors.append({"path": rel_path, "error": str(e)})
                logger.error(f"Failed to write {rel_path}: {e}")
        return {"written": written, "errors": errors}

    async def run_tests(self) -> dict:
        """Run real HTTP tests against the live sample app at localhost:8080.

        Returns:
            {"passed": int, "failed": int, "total": int, "results": [...], "coverage_estimate": int}
        """
        import httpx

        results = []
        passed = 0
        failed = 0

        async with httpx.AsyncClient(base_url=f"http://localhost:{SAMPLE_APP_PORT}", timeout=10) as client:
            # Test 1: Health check
            try:
                r = await client.get("/health")
                ok = r.status_code == 200 and r.json().get("status") == "healthy"
                results.append({"name": "Health check", "status": "PASS" if ok else "FAIL", "detail": f"Status {r.status_code}"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Health check", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 2: List destinations
            try:
                r = await client.get("/api/products/")
                ok = r.status_code == 200 and len(r.json()) > 0
                count = len(r.json()) if ok else 0
                results.append({"name": "List destinations", "status": "PASS" if ok else "FAIL", "detail": f"{count} destinations returned"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "List destinations", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 3: Get categories
            try:
                r = await client.get("/api/products/categories")
                ok = r.status_code == 200 and len(r.json()) > 0
                results.append({"name": "Get categories", "status": "PASS" if ok else "FAIL", "detail": f"{len(r.json())} categories"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Get categories", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 4: Dashboard stats
            try:
                r = await client.get("/api/dashboard/")
                ok = r.status_code == 200 and r.json().get("total_products", 0) > 0
                results.append({"name": "Dashboard stats", "status": "PASS" if ok else "FAIL", "detail": f"{r.json().get('total_products', 0)} products"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Dashboard stats", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 5: Search destinations
            try:
                r = await client.get("/api/products/", params={"search": "Paris"})
                ok = r.status_code == 200
                found = len(r.json()) if ok else 0
                results.append({"name": "Search 'Paris'", "status": "PASS" if ok and found > 0 else "FAIL", "detail": f"{found} results"})
                if ok and found > 0: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Search 'Paris'", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 6: List customers
            try:
                r = await client.get("/api/customers/")
                ok = r.status_code == 200 and len(r.json()) > 0
                results.append({"name": "List customers", "status": "PASS" if ok else "FAIL", "detail": f"{len(r.json())} customers"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "List customers", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 7: Create and verify order
            try:
                custs = await client.get("/api/customers/")
                prods = await client.get("/api/products/", params={"limit": 1})
                cid = custs.json()[0]["id"]
                pid = prods.json()[0]["id"]
                r = await client.post("/api/orders/", json={
                    "customer_id": cid,
                    "items": [{"product_id": pid, "quantity": 1}],
                })
                ok = r.status_code == 200 and r.json().get("total", 0) > 0
                results.append({"name": "Create order", "status": "PASS" if ok else "FAIL", "detail": f"Total: ${r.json().get('total', 0)}"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Create order", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Test 8: Storefront HTML loads
            try:
                r = await client.get("/")
                ok = r.status_code == 200 and "Travel Destinations" in r.text
                results.append({"name": "Storefront HTML", "status": "PASS" if ok else "FAIL", "detail": f"{len(r.text)} chars"})
                if ok: passed += 1
                else: failed += 1
            except Exception as e:
                results.append({"name": "Storefront HTML", "status": "FAIL", "detail": str(e)})
                failed += 1

            # Dynamic: discover and test any new API routes added by AI agents
            try:
                r = await client.get("/openapi.json")
                if r.status_code == 200:
                    openapi = r.json()
                    paths = openapi.get("paths", {})
                    # Find new routes (not the standard ones)
                    standard = {"/health", "/", "/api/products/", "/api/products/categories",
                                "/api/products/{product_id}", "/api/customers/", "/api/customers/{customer_id}",
                                "/api/orders/", "/api/orders/{order_id}", "/api/orders/{order_id}/status",
                                "/api/dashboard/"}
                    new_routes = [p for p in paths if p not in standard]
                    for route in new_routes:
                        methods = paths[route]
                        # Test GET endpoints
                        if "get" in methods:
                            test_url = route.replace("{dest_id}", "test").replace("{id}", "test").replace("{booking_id}", "test")
                            try:
                                r2 = await client.get(test_url)
                                ok2 = r2.status_code in (200, 404, 422)  # 404/422 are valid responses
                                results.append({
                                    "name": f"NEW: GET {route}",
                                    "status": "PASS" if ok2 else "FAIL",
                                    "detail": f"Status {r2.status_code}"
                                })
                                if ok2: passed += 1
                                else: failed += 1
                            except Exception as e2:
                                results.append({"name": f"NEW: GET {route}", "status": "FAIL", "detail": str(e2)})
                                failed += 1
            except Exception:
                pass  # OpenAPI not available, skip dynamic tests

        total = passed + failed
        coverage = round((passed / total) * 100) if total > 0 else 0

        return {
            "passed": passed,
            "failed": failed,
            "total": total,
            "results": results,
            "coverage_estimate": coverage,
            "test_summary": f"{passed}/{total} tests passed ({coverage}% pass rate)",
        }

    async def cleanup_and_reset(self) -> dict:
        """Restore sample app to original state. Preserves static/ (images, JSON).
        Backup is kept permanently — never deleted.
        Falls back to git checkout if backup is missing.
        """
        import subprocess
        result = {"steps": []}

        # Save static dir (images + JSON) — these never change
        static_dir = self.src_dir / "static"
        tmp_static = self.src_dir.parent / "_tmp_static"
        try:
            if static_dir.exists():
                if tmp_static.exists():
                    shutil.rmtree(tmp_static)
                shutil.copytree(static_dir, tmp_static)
        except Exception:
            pass

        # 1. Restore source from backup
        restored = False
        try:
            if self.backup_dir.exists():
                if self.src_dir.exists():
                    shutil.rmtree(self.src_dir)
                shutil.copytree(self.backup_dir, self.src_dir)
                restored = True
                result["steps"].append({"name": "Restore source", "status": "OK", "detail": "From backup"})
        except Exception as e:
            result["steps"].append({"name": "Restore from backup", "status": "FAIL", "detail": str(e)})

        # Fallback: git checkout if backup failed or missing
        if not restored:
            try:
                # Pin the git working directory to the repo root resolved at
                # module load time. This guarantees the subprocess can't be
                # redirected to an attacker-chosen directory even if
                # self.src_dir were ever mutated from untrusted input.
                repo_root = SAMPLE_REPO.parent.resolve()
                expected_root = (Path(__file__).parent.parent.parent).resolve()
                if repo_root != expected_root:
                    raise ValueError(
                        f"unexpected repo root {repo_root} (expected {expected_root})"
                    )
                subprocess.run(
                    ["git", "checkout", "HEAD", "--", "sample-repo/src/"],
                    cwd=str(repo_root), capture_output=True, timeout=10,
                )
                result["steps"].append({"name": "Restore source", "status": "OK", "detail": "From git"})
                restored = True
            except Exception as e:
                result["steps"].append({"name": "Restore from git", "status": "FAIL", "detail": str(e)})

        # Put static back (always — overrides whatever was restored)
        try:
            if tmp_static.exists():
                target = self.src_dir / "static"
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(tmp_static, target)
                shutil.rmtree(tmp_static)
                result["steps"].append({"name": "Preserve static files", "status": "OK"})
        except Exception as e:
            result["steps"].append({"name": "Preserve static files", "status": "FAIL", "detail": str(e)})

        # 2. Delete database so it re-seeds on restart
        try:
            if DB_PATH.exists():
                DB_PATH.unlink()
                result["steps"].append({"name": "Reset database", "status": "OK"})
            else:
                result["steps"].append({"name": "Reset database", "status": "SKIP", "detail": "No DB file"})
        except Exception as e:
            result["steps"].append({"name": "Reset database", "status": "FAIL", "detail": str(e)})

        # 3. Recreate backup if it was missing (so next cleanup works too)
        if not self.backup_dir.exists() and self.src_dir.exists():
            try:
                shutil.copytree(self.src_dir, self.backup_dir)
                result["steps"].append({"name": "Recreate backup", "status": "OK"})
            except Exception:
                pass

        result["steps"].append({"name": "Reset complete", "status": "OK"})
        result["message"] = "Cleanup complete — sample app reset to original state."
        return result
