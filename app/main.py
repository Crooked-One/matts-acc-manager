"""ACC Server Manager — FastAPI app for managing an Assetto Corsa
Competizione dedicated server running in Docker on Unraid.

v0.2: form-driven GUI with file-based live monitoring (ACC has no HTTP API),
Docker socket control, presets and results history.

Env vars:
  ACC_DATA_DIR          appdata root of the game server (mounted volume).
                        Default ./data. Expects cfg/, log/, results/ inside.
  ACC_CONFIG_DIR        optional override for the cfg folder path
  ACC_DOCKER_CONTAINER  game container name (default AssettoCorsaCompetizione)
  DOCKER_SOCKET         default /var/run/docker.sock
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from .acc_api import AccApi
from .config_store import CONFIG_FILES, ConfigStore
from .docker_ctl import DockerCtl
from .live_store import LiveStore
from .preset_store import PresetStore

DATA_DIR = os.environ.get("ACC_DATA_DIR", str(Path(__file__).resolve().parent.parent / "data"))
CFG_DIR = os.environ.get("ACC_CONFIG_DIR", str(Path(DATA_DIR) / "cfg"))

store = ConfigStore(CFG_DIR)
live = LiveStore(DATA_DIR)
presets = PresetStore(DATA_DIR)
docker = DockerCtl()
api = AccApi()  # optional HTTP extension point

app = FastAPI(title="Matt's ACC Manager", version="0.2.2")


class NoCacheStatic(BaseHTTPMiddleware):
    """Force browsers to revalidate static assets so GUI updates show up
    without a hard refresh (StaticFiles still sends ETag/Last-Modified, so
    revalidation is a cheap 304 when nothing changed)."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response


app.add_middleware(NoCacheStatic)


class ConfigUpdate(BaseModel):
    data: dict


class PresetBody(BaseModel):
    name: str
    label: str = ""
    configs: dict


class DockerAction(BaseModel):
    action: str


# ---------- config editing ----------
@app.get("/api/status")
def status():
    return store.status()


@app.get("/api/config/{name}")
def get_config(name: str):
    try:
        return store.read(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/config")
def get_all_configs():
    return store.read_all_present()


@app.put("/api/config/{name}")
def put_config(name: str, body: ConfigUpdate):
    try:
        return store.write(name, body.data)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except KeyError as e:
        raise HTTPException(400, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


# ---------- live monitoring (file-based) ----------
@app.get("/api/live")
def live_state():
    return live.state()


@app.get("/api/live/log")
def live_log(lines: int = 50):
    return {"lines": live.log_tail(lines), "clients_online": live.clients_online()}


@app.get("/api/live/results")
def live_results():
    return {"results": live.list_results()}


@app.get("/api/live/results/{name}")
def live_result(name: str):
    try:
        return live.read_result(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# ---------- optional HTTP API extension point ----------
@app.get("/api/live/probe")
async def live_probe():
    return await api.probe()


@app.get("/api/http/{endpoint}")
async def http_fetch(endpoint: str):
    return await api.fetch(endpoint)


# ---------- presets ----------
@app.get("/api/presets")
def presets_list():
    return {"presets": presets.list()}


@app.post("/api/presets")
def presets_create(body: PresetBody):
    try:
        return presets.save(body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.put("/api/presets/{name}")
def presets_update(name: str, body: PresetBody):
    try:
        return presets.save(body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.delete("/api/presets/{name}")
def presets_delete(name: str):
    try:
        return presets.delete(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e


@app.post("/api/presets/{name}/apply")
def presets_apply(name: str):
    """Merge a preset's config sections into the server's current config."""
    try:
        preset = presets.get(name)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    applied = []
    for section, values in (preset.get("configs") or {}).items():
        if section not in CONFIG_FILES:
            continue
        try:
            current = store.read(section)
        except FileNotFoundError:
            current = {}
        merged = {**current, **values}
        store.write(section, merged)
        applied.append(section)
    return {"applied": applied, "preset": preset.get("name") or name}


# ---------- docker control ----------
@app.get("/api/docker/status")
async def docker_status():
    return await docker.status()


@app.post("/api/docker")
async def docker_action(body: DockerAction):
    return await docker.action(body.action)


# ---------- UI ----------
STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")