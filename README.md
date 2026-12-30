# Matt's ACC Manager

**Version 0.3.3** — a web dashboard for managing an **Assetto Corsa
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
  `results/*.json`. Shows track, sessions, a parsed activity feed, health chips
  and recent results — with optional auto-refresh. The server writes its log in
  blocks, so the activity feed can be minutes behind.
- **Connected drivers** — who is on the server now, with race number and car, and
  how many clients are online. It keeps itself up to date. This comes from the
  output of the game container, through the Docker socket, and needs `--tty` on
  the **game server's** container, set once: see
  [Show who is online](#show-who-is-online).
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
- **Saved, but not live** — the game reads its settings only when it starts. The
  app shows on every tab how many saved settings the server is not using yet and
  lists them. From there you can restart, or restore the settings the server is
  running with. The app says that it cannot compare them until the game server
  has started once while the app was running, and whenever it cannot reach
  Docker. It keeps the settings of the last start in
  `<data>/running-settings.json`. That file holds the server's passwords, like
  the files in `cfg/` and `cfg-backups/`, and only the app's user may read it.

## Requirements

- An Unraid server (6.12 or newer works fine) with Docker enabled.
- A running **ACC dedicated server container** (e.g. the popular `ich777`
  ACC server image) whose files live in a folder containing `cfg/`, `log/`
  and `results/` subfolders.
- (Optional) the Docker socket mounted. Without it the app cannot start, stop or
  restart the game container, and cannot show who is online or which saved
  settings are not live. Everything else works. The socket gives full control of
  Docker, so a [socket proxy](#docker-socket-proxy-recommended) is recommended.
- (Optional) a TTY for the game server's container, to show who is online: see
  [Show who is online](#show-who-is-online).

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
   | Docker socket | `/var/run/docker.sock` — keep the default to enable the start/stop/restart buttons and to show who is online |
   | Game container name | The exact name of your ACC game container as shown in the Docker tab (default `AssettoCorsaCompetizione`) |

5. Click **Apply**. Unraid pulls `ghcr.io/matthewaasi/acc-manager:latest` and
   starts the container.

6. **Set up the game server's container** once, so that the app can
   [show who is online](#show-who-is-online).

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

Then set up the game server's container once, so that the app can
[show who is online](#show-who-is-online).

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

This is the container of ACC Manager. The container of the game server needs a
setting too, so that the app can [show who is online](#show-who-is-online).

## First steps after installing

1. Open `http://<unraid-ip>:8383` and sign in with `admin` / `admin`.
2. Choose a new password when asked. Do this straight after installing: until
   then, anyone who can reach the page can do it instead of you.
3. Check the **Server** tab — if it shows your server name, track and
   sessions, the appdata mapping is correct. Empty fields mean the mapped
   folder isn't the one containing `cfg/`.
4. Try the **Restart** button on the dashboard to confirm the Docker socket
   control works.
5. Set up the **game server's** container so that the dashboard can show who is
   online. The steps are in the next section.
6. Once things are configured the way you like, save a **Preset** so you can
   roll back later.

### Show who is online

The game server reports joins and leaves minutes late until its container gets
one extra setting, a TTY. Add it once, to the container of the **game server**,
not to the container of ACC Manager. ACC Manager also needs the Docker socket.

⚠ Do this while nobody is racing. It disconnects everyone who is on the server.

**Unraid**

1. On the Docker tab, click the icon of the game container and choose Edit.
2. Switch on Advanced View at the top right.
3. In Extra Parameters, add `--tty`. Keep what is already there, with a space in between.
4. Click Apply.

**Docker Compose**

1. Add `tty: true` to the service of the game server.
2. Run `docker compose up -d`.

**docker run**

1. Remove the game container. The folder it shares with this app stays.
2. Create it again with the same command plus `--tty`.

**Another tool**

Switch on the container option called TTY, then let the tool create the container again.

Restart Server in this app is not enough, because a restart keeps the old
container settings. Once the game server runs with the new setting, the
**Connected drivers** panel shows the drivers by itself.

### Docker socket proxy (recommended)

The app works with the real Docker socket, but whoever can use that socket can
control every container and, through Docker, the whole server. Mounting it
read-only does not change that. A socket proxy sits in between and passes on
only the requests you allow. This matters most if the app can be reached from
the internet.

ACC Manager needs these five requests and no others. Replace
`AssettoCorsaCompetizione` with the name of your game container.

| Method | Path | Needed for |
| --- | --- | --- |
| `GET` | `/containers/AssettoCorsaCompetizione/json` | The state of the game container; also needed to show who is online and which saved settings are not live |
| `GET` | `/containers/AssettoCorsaCompetizione/logs` | Showing who is online |
| `POST` | `/containers/AssettoCorsaCompetizione/start` | The Start button |
| `POST` | `/containers/AssettoCorsaCompetizione/stop` | The Stop button |
| `POST` | `/containers/AssettoCorsaCompetizione/restart` | The Restart button |

For example, as parameters of
[wollomatic/socket-proxy](https://github.com/wollomatic/socket-proxy):

```text
-proxysocketendpoint=/proxy/docker.sock
-allowGET=/containers/AssettoCorsaCompetizione/(json|logs)
-allowPOST=/containers/AssettoCorsaCompetizione/(start|stop|restart)
```

Put each one in single quotes in a shell or a Compose file.

- The proxy must offer a Unix socket, because the app cannot use a TCP address.
  In the example, `-proxysocketendpoint` does that. `/proxy` is a folder or volume
  that you map into both containers. The proxy must be able to write in it.
- In the container of ACC Manager, set `DOCKER_SOCKET` to `/proxy/docker.sock` and
  remove the mapping of the real `/var/run/docker.sock`. Only the proxy gets that one,
  and its user must be allowed to use it.
- `logs` gives ACC Manager all output of the game container, which includes the
  names and Steam IDs of drivers.
- Map the folder and not the socket file itself. If the proxy makes a new socket,
  the app then finds it. With the file mapped, ACC Manager would keep the old one
  until you restart it.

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
| `ACC_DOCKER_CONTAINER` | `AssettoCorsaCompetizione` | Game container name, to control it and to read who is online. |
| `DOCKER_SOCKET` | `/var/run/docker.sock` | Docker socket path, for example that of a [socket proxy](#docker-socket-proxy-recommended). |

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
- **"The app cannot show who is online yet"** — the game server's container runs
  without a TTY. Add `--tty` to it as in [Show who is online](#show-who-is-online).
  Adding it to the container of ACC Manager, or only restarting the game server,
  does not help.
- **"The app could not tell that this request came from its own page"** — reload the
  page. Requests that change presets are refused when they come from another website.
  Behind some reverse proxies, a page that was open during an update looks like one.
- **Forgot the password** — delete `<appdata>/auth.json`, sign in with `admin` /
  `admin` and choose a new password straight away.
- **The right password is refused** — check the container log. If it says that
  the password file cannot be read, `auth.json` is damaged and every sign-in is
  refused. Reset it as for a forgotten password. If the password was set with
  `ACC_AUTH_PASS`, see **Authentication**: that variable is no longer used.
- **Connected drivers says it cannot read the game container's output** — look
  in the container log of ACC Manager for "Cannot tell who is online". If the
  reason is `HTTP 403`, a Docker socket proxy refuses the request: allow the
  paths under [Docker socket proxy](#docker-socket-proxy-recommended).

## Notes / assumptions

- ACC config layout follows the current Kunos scheme: JSON files in `cfg/`. If
  your server is older and uses `server_cfg` (INI), an INI parser can be added.
- Live monitoring is file-based because ACC dedicated servers don't expose an
  HTTP API. Who is online comes from the output of the game container, because
  the log is minutes late. For everything else the dashboard reads the snapshots,
  log and results the server
  writes.