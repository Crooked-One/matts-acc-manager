"""ACC Server Manager — small FastAPI app for managing an Assetto Corsa
Competizione dedicated server running in Docker on Unraid.

Env vars:
  ACC_CONFIG_DIR   path to the server's cfg folder (mounted volume). Default ./data/cfg
  ACC_LIVE_API_URL base URL of the ACC server's HTTP API (for live monitor)
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .acc_api import AccApi
from .config_store import CONFIG_FILES, ConfigStore

CFG_DIR = os.environ.get("ACC_CONFIG_DIR", str(Path(__file__).resolve().parent.parent / "data" / "cfg"))
store = ConfigStore(CFG_DIR)
api = AccApi()

app = FastAPI(title="ACC Server Manager", version="0.1.0")


class ConfigUpdate(BaseModel):
    data: dict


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


@app.get("/api/live/probe")
async def live_probe():
    return await api.probe()


@app.get("/api/live/{endpoint}")
async def live_fetch(endpoint: str):
    return await api.fetch(endpoint)


class ControlRequest(BaseModel):
    action: str
    payload: dict | None = None


@app.post("/api/control")
async def control(body: ControlRequest):
    return await api.control(body.action, body.payload)


# ---------- UI ----------
STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")