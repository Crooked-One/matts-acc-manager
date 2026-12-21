"""Docker socket control for the ACC game container.

Talks to /var/run/docker.sock directly (no docker CLI needed inside the
manager container). Degrades gracefully when the socket is not mounted, e.g.
during local development.

Env vars:
  DOCKER_SOCKET          default /var/run/docker.sock
  ACC_DOCKER_CONTAINER   default AssettoCorsaCompetizione
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx

SOCKET = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")
CONTAINER = os.environ.get("ACC_DOCKER_CONTAINER", "AssettoCorsaCompetizione")
ACTIONS = ("start", "stop", "restart")
TIMEOUT_SECONDS = 15


class DockerCtl:
    def __init__(self, socket: str = SOCKET, container: str = CONTAINER):
        self.socket = socket
        self.container = container

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(uds=self.socket),
            base_url="http://localhost",
            timeout=TIMEOUT_SECONDS,
        )

    def _explain(self, e: httpx.HTTPError) -> str:
        """A short reason to show to the user."""
        if isinstance(e, httpx.TimeoutException):
            return f"no response from Docker within {TIMEOUT_SECONDS} seconds"
        if isinstance(e, httpx.HTTPStatusError):
            if e.response.status_code == 404:
                return f"container “{self.container}” not found"
            try:
                message = str(e.response.json()["message"])[:200]
            except (ValueError, KeyError, TypeError):
                message = ""
            return f"Docker reported an error (HTTP {e.response.status_code})" + (f": {message}" if message else "")
        return "cannot reach Docker" + (f": {e}" if str(e) else "")

    def _unavailable(self, reason: str) -> dict[str, Any]:
        return {"ok": False, "error": reason,
                "hint": "mount /var/run/docker.sock into the manager container to enable control"}

    async def status(self) -> dict[str, Any]:
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}")
        try:
            async with self._client() as c:
                r = await c.get(f"/containers/{self.container}/json")
                r.raise_for_status()
                d = r.json()
                state = d.get("State", {})
                return {
                    "ok": True,
                    "container": self.container,
                    "status": state.get("Status", "unknown"),
                    "running": state.get("Running", False),
                }
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e)}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    async def action(self, action: str) -> dict[str, Any]:
        if action not in ACTIONS:
            return {"ok": False, "error": f"action must be one of {', '.join(ACTIONS)}"}
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}")
        try:
            async with self._client() as c:
                r = await c.post(f"/containers/{self.container}/{action}")
                if r.status_code == 304:
                    return {"ok": True, "action": action, "note": "already in desired state"}
                r.raise_for_status()
                return {"ok": True, "action": action}
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e)}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}