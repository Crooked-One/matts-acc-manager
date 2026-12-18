# Matt's ACC Manager

**Version 0.2.4.2** — a web dashboard for managing an **Assetto Corsa
Competizione** dedicated server running in Docker on Unraid, so you can stop
hand-editing JSON config files.

## What it does

- **Built-in login** — a sign-in page gates the GUI (no browser popup). Default
  credentials are `admin` / `admin`; change the password from the **Account**
  tab. Sessions last 30 days.
- **Config editing** — friendly, form-driven tabs for the seven ACC config
  files: `settings.json` (server name, passwords, car group, rating gates),
  `configuration.json` (ports, lobby registration), `event.json` (track,
  sessions, weather), `eventRules.json`, `assistRules.json`, `entrylist.json`
  and `bop.json`.
  - Files are always written as **UTF-16LE with BOM**, as Kunos requires.
  - A timestamped **backup** is kept in `cfg-backups/` before every save.
  - Light validation (e.g. warns if the race weekend has no non-race session).
- **Live monitoring** — ACC has no HTTP API, so the dashboard reads the
  server's own files: `cfg/current/*.txt` snapshots, `log/server.log` and
  `results/*.json`. Shows track, sessions, clients online, a parsed activity
  feed, health chips and recent results — with optional auto-refresh.
- **Presets** — snapshot the current config and re-apply it later (with a
  preview/diff of what will change).
- **Race control** — start / restart / stop the game container via the Docker
  socket, straight from the dashboard.

## Authentication

The GUI is protected by a built-in login — a styled sign-in page, not the
browser's Basic-auth popup.

- **Default credentials:** `admin` / `admin`.
- **Set them at deploy time** with the `ACC_AUTH_USER` / `ACC_AUTH_PASS`
  environment variables (the Unraid template exposes both as form fields).
- **Change the password in-app** from the **Account** tab. The new password is
  stored hashed (PBKDF2-SHA256) in `<data>/auth.json`, so it survives container
  updates. Once that file exists it takes precedence over the env vars.
- Sessions live in an HttpOnly cookie and last 30 days. Restarting the
  container just means signing in again.

To reset a forgotten password, delete `<data>/auth.json` (then sign in with the
env-var credentials, or the `admin` / `admin` defaults).

## Run locally (development)

```powershell
pip install -r requirements.txt
$env:ACC_CONFIG_DIR = "data\cfg"   # point at your ACC server's cfg folder
uvicorn app.main:app --reload --port 8383
```

Then open http://localhost:8383 and sign in with `admin` / `admin`.

## Deploy on Unraid

1. The image is published at `ghcr.io/matthewaasi/acc-manager` (tags:
   `latest`, plus each version).
2. On Unraid, add a container from the template in
   `unraid/acc-server-manager.xml`, mapping:
   - `/mnt/cache/appdata/assettocorsacompetizione` → `/data` (rw) — your ACC
     server's appdata folder (contains `cfg/`, `log/`, `results/`).
   - `/var/run/docker.sock` → `/var/run/docker.sock` (rw) — enables the
     start/stop/restart buttons.
   - port `8383` → `8383`.
   - set `ACC_DOCKER_CONTAINER` to your game container's name (default
     `AssettoCorsaCompetizione`), and optionally `ACC_AUTH_USER` /
     `ACC_AUTH_PASS`.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `ACC_DATA_DIR` | `./data` | Appdata root of the game server (expects `cfg/`, `log/`, `results/`). |
| `ACC_CONFIG_DIR` | `<ACC_DATA_DIR>/cfg` | Override for the cfg folder path. |
| `ACC_DOCKER_CONTAINER` | `AssettoCorsaCompetizione` | Game container name to control. |
| `DOCKER_SOCKET` | `/var/run/docker.sock` | Docker socket path. |
| `ACC_AUTH_USER` | `admin` | GUI login username. |
| `ACC_AUTH_PASS` | `admin` | GUI login password. |

## Notes / assumptions

- ACC config layout follows the current Kunos scheme: JSON files in `cfg/`. If
  your server is older and uses `server_cfg` (INI), an INI parser can be added.
- Live monitoring is file-based because ACC dedicated servers don't expose an
  HTTP API; the dashboard reads the snapshots, log and results the server
  writes.