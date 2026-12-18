"""Live monitoring + race control against the ACC dedicated server.

The ACC server exposes a small HTTP JSON API on its http port. The exact
endpoint set varies by server build, so endpoints are configurable via
environment variables and we degrade gracefully: unknown endpoints return
the raw upstream JSON or a clear error.

Env vars:
  ACC_LIVE_API_URL   base URL, e.g. http://192.168.1.50:8080  (default below)
  ACC_ADMIN_API_URL  optional separate base URL for admin/control actions
"""
from __future__ import annotations

import os
from typing import Any

import httpx

DEFAULT_LIVE_URL = "http://localhost:8080"

# Candidate read endpoints, tried in order when probing
PROBE_ENDPOINTS = ["/live", "/sessions", "/events", "/results", "/status", "/"]


class AccApi:
    def __init__(self, live_url: str | None = None, admin_url: str | None = None, timeout: float = 5.0):
        self.live_url = (live_url or os.environ.get("ACC_LIVE_API_URL") or DEFAULT_LIVE_URL).rstrip("/")
        self.admin_url = (admin_url or os.environ.get("ACC_ADMIN_API_URL") or self.live_url).rstrip("/")
        self.timeout = timeout

    async def _get(self, base: str, path: str) -> dict[str, Any]:
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url)
            r.raise_for_status()
            try:
                return {"ok": True, "status": r.status_code, "data": r.json()}
            except ValueError:
                return {"ok": True, "status": r.status_code, "data": {"raw": r.text[:2000]}}

    async def _post(self, base: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(url, json=payload or {})
            try:
                body: Any = r.json()
            except ValueError:
                body = {"raw": r.text[:2000]}
            return {"ok": r.is_success, "status": r.status_code, "data": body}

    # ---------- monitoring ----------
    async def probe(self) -> dict[str, Any]:
        """Check which live endpoints actually answer on this server build."""
        results: dict[str, Any] = {"live_url": self.live_url, "endpoints": {}}
        for ep in PROBE_ENDPOINTS:
            try:
                res = await self._get(self.live_url, ep)
                results["endpoints"][ep] = {"ok": True, "status": res["status"]}
            except Exception as e:  # noqa: BLE001
                results["endpoints"][ep] = {"ok": False, "error": str(e)}
        results["reachable"] = any(v["ok"] for v in results["endpoints"].values())
        return results

    async def fetch(self, endpoint: str) -> dict[str, Any]:
        ep = endpoint if endpoint.startswith("/") else "/" + endpoint
        try:
            return await self._get(self.live_url, ep)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e), "endpoint": ep}

    # ---------- race control ----------
    async def control(self, action: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """Send an admin/control action.

        ACC builds differ: some expose POST admin endpoints here; others only
        accept in-game chat commands (/next, /restart, /kick ...). We map a
        few common actions to plausible endpoints and return the raw response
        so the UI can show exactly what the server said.
        """
        endpoints = {
            "next_session": "/admin/next",
            "restart_session": "/admin/restart",
            "kick": "/admin/kick",
            "message": "/admin/message",
            "restart_server": "/admin/restart",
        }
        path = endpoints.get(action)
        if path is None:
            return {"ok": False, "error": f"Unknown action '{action}'. Known: {', '.join(endpoints)}"}
        try:
            return await self._post(self.admin_url, path, payload)
        except Exception as e:  # noqa: BLE001
            return {
                "ok": False,
                "error": str(e),
                "hint": "If your ACC build has no admin REST API, use the in-game "
                        "chat with the admin password: /admin <pass>, then "
                        "/next, /restart or /kick <name>.",
            }