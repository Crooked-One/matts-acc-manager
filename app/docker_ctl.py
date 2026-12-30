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
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx

SOCKET = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")
CONTAINER = os.environ.get("ACC_DOCKER_CONTAINER", "AssettoCorsaCompetizione")
ACTIONS = ("start", "stop", "restart")
STATUS_TIMEOUT_SECONDS = 15
OUTPUT_TIMEOUT_SECONDS = 8  # without any new data
# Docker answers a restart only after the container has stopped and started again.
ACTION_TIMEOUT_SECONDS = 45


class OutputUnreadable(Exception):
    """Why the output of the game container says nothing. For the container log, so without names
    of drivers."""


class DockerCtl:
    def __init__(self, socket: str = SOCKET, container: str = CONTAINER):
        self.socket = socket
        self.container = container

    def _client(self, timeout: int) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(uds=self.socket),
            base_url="http://localhost",
            timeout=timeout,
        )

    def _explain(self, e: httpx.HTTPError, timeout: int) -> str:
        """A short reason to show to the user."""
        if isinstance(e, httpx.TimeoutException):
            return f"no response from Docker within {timeout} seconds"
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
        return (await self.inspect())[0]

    async def inspect(self, timeout: int = STATUS_TIMEOUT_SECONDS) -> tuple[dict[str, Any], dict[str, Any]]:
        """The status for the page, and all that Docker says about the container. The second one
        holds the container's environment, so it must not leave the app."""
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}"), {}
        try:
            async with self._client(timeout) as c:
                r = await c.get(f"/containers/{self.container}/json")
                r.raise_for_status()
                d = r.json()
                state = d.get("State", {})
                return {
                    "ok": True,
                    "container": self.container,
                    "status": state.get("Status", "unknown"),
                    "running": state.get("Running", False),
                }, d
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e, timeout)}, {}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}, {}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}, {}

    async def output(self, *, since: int = 0, tail: int | None = None) -> AsyncIterator[list[bytes]]:
        """What the container has printed, a batch of whole lines at a time. Each line begins with
        Docker's time stamp. Only for a container with a TTY: without one, Docker mixes binary
        headers into it."""
        params = {"stdout": 1, "stderr": 1, "timestamps": 1, "since": since, "tail": tail or "all"}
        try:
            async with self._client(OUTPUT_TIMEOUT_SECONDS) as c:
                async with c.stream("GET", f"/containers/{self.container}/logs", params=params) as r:
                    if r.is_error:
                        await r.aread()
                        r.raise_for_status()
                    rest = b""
                    async for chunk in r.aiter_bytes():
                        *lines, rest = (rest + chunk).split(b"\n")
                        if lines:
                            yield lines
        except httpx.HTTPError as e:
            raise OutputUnreadable(self._explain(e, OUTPUT_TIMEOUT_SECONDS)) from e

    async def action(self, action: str) -> dict[str, Any]:
        if action not in ACTIONS:
            return {"ok": False, "error": f"action must be one of {', '.join(ACTIONS)}"}
        if not Path(self.socket).exists():
            return self._unavailable(f"docker socket not found at {self.socket}")
        try:
            async with self._client(ACTION_TIMEOUT_SECONDS) as c:
                r = await c.post(f"/containers/{self.container}/{action}")
                if r.status_code == 304:
                    return {"ok": True, "action": action, "note": "already in desired state"}
                r.raise_for_status()
                return {"ok": True, "action": action}
        except httpx.HTTPError as e:
            return {"ok": False, "error": self._explain(e, ACTION_TIMEOUT_SECONDS)}
        except FileNotFoundError:
            return {"ok": False, "error": f"docker socket not found at {self.socket}",
                    "hint": "mount /var/run/docker.sock into the manager container to enable control"}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}