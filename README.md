# Matt's ACC Manager

**Version 0.1** — a small web dashboard for managing an **Assetto Corsa
Competizione** dedicated server running in Docker on Unraid, so you can stop
hand-editing JSON files.

## What it does

- **Config editing** — friendly tabs for the seven ACC config files:
  `settings.json` (server name, passwords, car group, rating gates),
  `configuration.json` (ports, lobby registration), `event.json` (track,
  sessions, weather), `eventRules.json`, `assistRules.json`, `entrylist.json`
  and `bop.json`.
  - Files are always written as **UTF-16LE with BOM**, as Kunos requires.
  - A timestamped **backup** is kept in `cfg-backups/` before every save.
  - Light validation (e.g. warns if the race weekend has no non-race session).
- **Live monitoring** — probes the ACC server's HTTP API and shows raw JSON
  from endpoints like `/live`, `/sessions`, `/events`, `/results`, with
  optional auto-refresh.
- **Race control** — buttons for next session / restart / message / kick /
  server restart, sent to the server's admin API when the build exposes one.
  If not, the UI tells you to use in-game chat (`/admin <password>`).

## Run locally (development)

```powershell
pip install -r requirements.txt
$env:ACC_CONFIG_DIR = "data\cfg"   # point at your ACC server's cfg folder
uvicorn app.main:app --reload --port 8383
```

Then open http://localhost:8383.

## Deploy on Unraid

1. Build the image (or push it to a registry):
   `docker build -t yourname/acc-manager:latest .`
2. On Unraid, add a container from the template in `unraid/acc-server-manager.xml`
   (or add it manually), mapping:
   - `/mnt/user/appdata/acc-server/server/cfg` → `/data/cfg` (rw)
   - port `8383` → `8383`
   - set `ACC_LIVE_API_URL` to your ACC server's HTTP API URL.

## Notes / assumptions

- ACC config layout follows the current Kunos scheme: JSON files in
  `server/cfg` (see the SurvivalServers wiki for details). If your server is
  older and uses `server_cfg` (INI), tell me and we'll add an INI parser.
- The live/control endpoints vary between ACC builds; the Dashboard's
  "Probe live API" button shows exactly which ones answer on your server.