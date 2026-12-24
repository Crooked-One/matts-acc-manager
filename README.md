# Matt's ACC Manager

**Version 0.3.2** — a web dashboard for managing an **Assetto Corsa
Competizione** dedicated server running in Docker on Unraid, so you can stop
hand-editing JSON config files.

## What it does

- **Built-in login** — a sign-in page gates the GUI (no browser popup). Sign in
  with `admin` / `admin` the first time, then choose your own password. Sessions
  last 30 days.
- **Config editing** — friendly, form-driven tabs for the seven ACC config
  files: `settings.json` (server name, passwords, car group, rating gates),
  `configuration.json` (ports, lobby registration), `event.json` (track,
  sessions, weather), `eventRules.json`, `assistRules.json`, `entrylist.json`
  and `bop.json`.
  - Files are always written as **UTF-16LE with BOM**, as Kunos requires.
  - A timestamped **backup** is kept in `cfg-backups/` before every save.
  - A save that the disk refuses, for example because it is **full**, leaves the old file as it
    was, and applying a preset changes all its files or none. The page says which file and why.
  - Every save is **checked** first: value types and ranges, ports, session types, a practice or
    qualifying session, and the few settings the server needs. If anything is wrong,
    nothing is written and the page lists each problem. A tab warns about problems in
    its file, and a tab whose file is not valid JSON shows the text for repair.
  - A save **leaves out settings that are not in the file**. The form shows them as "(not set)"
    or as an empty field, and the game server decides what it uses for them. They are written
    once you give them a value.
  - A save **never silently undoes a newer change**. If the settings were changed after the
    tab loaded them, by another window, a preset or a text editor, nothing is written. The
    page shows both sides and offers to save the changes that do not conflict, to load
    the newer settings, or to save anyway. A page opened before this check was added, or a
    script that uses `PUT /api/config/<name>`, still replaces the whole file.
- **Live monitoring** — ACC has no HTTP API, so the dashboard reads the
  server's own files: `cfg/current/*.txt` snapshots, `log/server.log` and
  `results/*.json`. Shows track, sessions, clients online, a parsed activity
  feed, health chips and recent results — with optional auto-refresh.
- **Presets** — save the current race settings and re-apply them later (with a
  preview/diff of what will change). The server name, passwords, car slots and
  network settings belong to the server and are never part of a preset. Presets
  can be **exported** to a file and **imported** on another server. Applying or
  importing first asks whether to restart the server, because the game reads its
  settings only when it starts. Exported
  files contain the driver names, nationalities and Steam IDs from the entry
  list.
- **Race control** — start / restart / stop the game container via the Docker
  socket, straight from the dashboard.

## Requirements

- An Unraid server (6.12 or newer works fine) with Docker enabled.
- A running **ACC dedicated server container** (e.g. the popular `ich777`
  ACC server image) whose files live in a folder containing `cfg/`, `log/`
  and `results/` subfolders.
- (Optional) the Docker socket mounted, so the dashboard can start/stop/
  restart the game container for you.

## Deploy on Unraid

### Option 1 — install the template (recommended)

1. **Copy the template onto the server.** Save this repo's
   `unraid/acc-server-manager.xml` to:

   ```
   /boot/config/plugins/dockerMan/templates-user/acc-server-manager.xml
   ```

   You can do this with the WebFile Manager plugin, or over SSH with:

   ```bash
   curl -L https://raw.githubusercontent.com/matthewaasi/matts-acc-manager/main/unraid/acc-server-manager.xml \
     -o /boot/config/plugins/dockerMan/templates-user/acc-server-manager.xml
   ```

2. **Refresh the Docker tab** in the Unraid web UI (F5).

3. Click **Add Container** and pick **Matt's ACC Manager** from the template
   dropdown (type `ACC` in the filter box if the list is long).

4. **Fill in the template form:**

   | Field | What to enter |
   | --- | --- |
   | Web UI Port | `8383` (change if something else already uses it) |
   | ACC appdata folder | Your ACC server's appdata folder, e.g. `/mnt/cache/appdata/assettocorsacompetizione`. For the ich777 container this is its **ServerFiles** path — it must contain `cfg/`, `log/` and `results/`. |
   | Docker socket | `/var/run/docker.sock` — keep the default to enable the start/stop/restart buttons |
   | Game container name | The exact name of your ACC game container as shown in the Docker tab (default `AssettoCorsaCompetizione`) |

5. Click **Apply**. Unraid pulls `ghcr.io/matthewaasi/acc-manager:latest` and
   starts the container.

### Option 2 — add the container manually

If you'd rather not install the template file, use **Docker tab → Add
Container → Add Container** and configure:

- **Repository:** `ghcr.io/matthewaasi/acc-manager:latest`
- **Port:** `8383` → `8383`
- **Keychain/volumes:**
  - `/mnt/cache/appdata/assettocorsacompetizione` → `/data` (rw)
  - `/var/run/docker.sock` → `/var/run/docker.sock` (rw, optional)
- **Environment variables:**
  - `ACC_DATA_DIR` = `/data`
  - `ACC_DOCKER_CONTAINER` = `AssettoCorsaCompetizione` (your game container's name)

### Other Docker hosts

The image is plain Docker, so a `docker run` works anywhere:

```bash
docker run -d \
  --name acc-manager \
  --restart unless-stopped \
  -p 8383:8383 \
  -v /path/to/acc/appdata:/data \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -e ACC_DATA_DIR=/data \
  -e ACC_DOCKER_CONTAINER=AssettoCorsaCompetizione \
  ghcr.io/matthewaasi/acc-manager:latest
```

## First steps after installing

1. Open `http://<unraid-ip>:8383` and sign in with `admin` / `admin`.
2. Choose a new password when asked. Do this straight after installing: until
   then, anyone who can reach the page can do it instead of you.
3. Check the **Server** tab — if it shows your server name, track and
   sessions, the appdata mapping is correct. Empty fields mean the mapped
   folder isn't the one containing `cfg/`.
4. Try the **Restart** button on the dashboard to confirm the Docker socket
   control works.
5. Once things are configured the way you like, save a **Preset** so you can
   roll back later.

## Optional: HTTPS via a SWAG reverse proxy

A ready-made sample config lives at `unraid/swag/accmanagement.subdomain.conf`.
To expose the dashboard at a domain like `https://acc.example.com`:

1. Copy it into your SWAG container's proxy-confs folder:
   `/mnt/user/appdata/swag/config/nginx/proxy-confs/`.
2. Edit the copy: set `server_name` to your domain and point `proxy_pass` at
   your Unraid server's IP and the published port (e.g.
   `http://10.0.0.101:8383`).
3. Make sure DNS (A record or CNAME) for the domain points at your public IP,
   and add the domain to your SWAG container's **Domain Names** / `SUBDOMAINS`
   setting so Let's Encrypt covers it.
4. Restart the SWAG container.

## Authentication

The GUI is protected by a built-in login — a styled sign-in page, not the
browser's Basic-auth popup.

- **First sign-in:** `admin` / `admin`. The app then asks for a new password and
  opens only after that.
- **Change the password later** in the **Account** tab. It is stored hashed
  (PBKDF2-SHA256) in `<data>/auth.json`, so it survives container updates.
- Sessions live in an HttpOnly cookie and last 30 days. They survive a restart
  or an update of the container.

To reset a forgotten password, delete `<data>/auth.json`. Then sign in with
`admin` / `admin` and choose a new password straight away: until you do, anyone
who can reach the page can do it instead of you.

**Updating from a version with `ACC_AUTH_USER` and `ACC_AUTH_PASS`:** they no
longer have any effect, so remove them from the container settings. If you never
changed the password in the app, the login is `admin` / `admin` after the
update. To keep your login instead, change the password in the **Account** tab
before you update.

## Run locally (development)

Requires Python 3.12 (the image is built on `python:3.12-slim`). The repo
ships with a sample `data/` folder you can point at for quick testing:

```powershell
pip install -r requirements.txt
$env:ACC_CONFIG_DIR = "data\cfg"   # point at your ACC server's cfg folder
uvicorn app.main:app --reload --port 8383
```

Then open http://localhost:8383, sign in with `admin` / `admin` and choose a new
password.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `ACC_DATA_DIR` | `./data` | Appdata root of the game server (expects `cfg/`, `log/`, `results/`). |
| `ACC_CONFIG_DIR` | `<ACC_DATA_DIR>/cfg` | Override for the cfg folder path. |
| `ACC_DOCKER_CONTAINER` | `AssettoCorsaCompetizione` | Game container name to control. |
| `DOCKER_SOCKET` | `/var/run/docker.sock` | Docker socket path. |

## Troubleshooting

- **Can't reach the web UI** — confirm the container is running in the Docker
  tab and port `8383` is published. Try `http://<unraid-ip>:8383` from a
  machine on the LAN before debugging anything else.
- **Tabs show empty fields / no config files** — the appdata mapping must
  point at the folder that contains `cfg/`, `log/` and `results/`. For the
  ich777 container that's its *ServerFiles* path, not the whole appdata share.
- **Start/stop/restart buttons fail** — the Docker socket must be mounted, and
  *Game container name* must match your game container's name exactly (as
  shown in the Docker tab, not its image name).
- **"The app could not tell that this request came from its own page"** — reload the
  page. Requests that change presets are refused when they come from another website.
  Behind some reverse proxies, a page that was open during an update looks like one.
- **Forgot the password** — delete `<appdata>/auth.json`, sign in with `admin` /
  `admin` and choose a new password straight away.
- **The right password is refused** — check the container log. If it says that
  the password file cannot be read, `auth.json` is damaged and every sign-in is
  refused. Reset it as for a forgotten password. If the password was set with
  `ACC_AUTH_PASS`, see **Authentication**: that variable is no longer used.

## Notes / assumptions

- ACC config layout follows the current Kunos scheme: JSON files in `cfg/`. If
  your server is older and uses `server_cfg` (INI), an INI parser can be added.
- Live monitoring is file-based because ACC dedicated servers don't expose an
  HTTP API; the dashboard reads the snapshots, log and results the server
  writes.