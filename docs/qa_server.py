#!/usr/bin/env python3
"""Start and stop a disposable local copy of ACC Manager for QA.

    python3 docs/qa_server.py start [FEATURE]  start it (seeds data on first run)
    python3 docs/qa_server.py stop           stop it, keep its data
    python3 docs/qa_server.py restart        load backend code changes, keep data
    python3 docs/qa_server.py reset [FEATURE]  back to freshly seeded data
    python3 docs/qa_server.py status         what is running, and where
    python3 docs/qa_server.py docker MODE    choose how the fake Docker behaves
    python3 docs/qa_server.py game WHAT ...  let something happen on the game server
    python3 docs/qa_server.py known          restart the game server if needed, until the app knows
                                             which settings it started with; prints what the app says
    python3 docs/qa_server.py clean          stop it and delete .qa/

FEATURE names a file in docs/qa_fixtures/ that adds test data for one feature.
It is remembered until another one is given.

It runs the code in this checkout, but everything it writes goes to .qa/ (which
git ignores). It never uses ./data, port 8383 or the real Docker socket: Docker
is a small fake that records restart requests in .qa/docker.log. MODE is one of
  ok       requests succeed (default)
  fail     Docker answers with an error
  missing  the game container does not exist
  slow     Docker never answers in time (the app gives up on a start, stop or
           restart after 45 seconds)
  slow-ok  a start, stop or restart takes 20 seconds and succeeds
  none     there is no Docker socket
  hang     Docker takes requests and never answers
  no-output  the output of the game container cannot be read (HTTP 501)
  stall    the output stops halfway for 5 seconds

The fake game container prints what a real one prints (docs/qa_container.py). WHAT is one of
  join NAME [NUMBER [MODEL]]  a driver joins; prints the number of the connection
  connect             somebody connects and has not given a name; prints the same
  leave CONNECTION    that one leaves
  say LINE            the server prints this line
  restart             the container is restarted, but not by the app
  begin               the game starts again inside its container, which has no new start for Docker
  status WORD         what Docker says about the container: running, exited, paused, ...
  create on|off       the container is created again, with or without a TTY
  forget              Docker deletes the output so far
A new one, with a TTY and nobody on the server, is made by reset, and by start if it was stopped.
Two seconds after the game has started it writes the five files of cfg/current/, as a real one does.
Only the first one after start or reset does not: it runs already, and what it wrote is the test data.

Whichever python3 starts it, this script and the app both run on the repo's
.venv. Set QA_PYTHON to use another interpreter, and QA_PORT to use another port
(default 8390). Standard library only, so stop and clean work without a .venv.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import http.cookiejar
import importlib.util
import json
import os
import shutil
import signal
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from qa_container import UTC, Container

sys.dont_write_bytecode = True  # no __pycache__ next to the fixtures
ROOT = Path(__file__).resolve().parent.parent
QA = ROOT / ".qa"
DATA = QA / "data"
FIXTURES = QA / "fixtures"
PORT = int(os.environ.get("QA_PORT", "8390"))
# 127.0.0.1, not localhost: cookies ignore the port, so using localhost would
# share a login cookie with the normal dev server on localhost:8383.
URL = f"http://127.0.0.1:{PORT}"
USER = PASSWORD = "admin"  # stored by seed(). Without auth.json the app asks for a new password first
CONTAINER = "qa-fake-acc-server"
MODES = ("ok", "fail", "missing", "slow", "slow-ok", "none", "hang", "no-output", "stall")
GAME = QA / "container.json"  # the fake game container
SOCK = QA / "docker.sock"
if len(str(SOCK)) > 100:  # macOS limits socket paths to 104 bytes
    SOCK = Path(tempfile.gettempdir()) / f"accqa-{hashlib.sha1(str(QA).encode()).hexdigest()[:10]}.sock"
SOCK_OFF = SOCK.with_suffix(".off")
CURRENT = ("configuration", "settings", "event", "eventRules", "entrylist")  # what the game writes to cfg/current/
CURRENT_AFTER = 2  # seconds after its start


# ---------- test data ----------
def steam(n: int) -> str:
    return f"S7656119800000{n:04d}"


def configs(prefix: str, track: str, group: str, admin: int, slots: int, port: int) -> dict:
    """One full set of config sections. Identity values start with `prefix`,
    so a leak shows up as a plain text match."""
    return {
        "configuration": {"udpPort": port, "tcpPort": port + 1, "maxConnections": 40,
                          "registerToLobby": 0, "lanDiscovery": 0, "configVersion": 1},
        "settings": {
            "serverName": f"{prefix}-server-name", "password": f"{prefix}-join-pw",
            "adminPassword": f"{prefix}-admin-pw", "spectatorPassword": f"{prefix}-spec-pw",
            "centralEntryListPath": f"{prefix}-central-path", "customUnknownKey": f"{prefix}-unknown-key",
            "carGroup": group, "maxCarSlots": slots, "safetyRatingRequirement": 50,
            "racecraftRatingRequirement": -1, "trackMedalsRequirement": 1, "isRaceLocked": 1,
            "isPrepPhaseLocked": 0, "shortFormationLap": 1, "formationLapType": 3,
            "doDriverSwapBroadcast": 1, "allowAutoDQ": 0, "randomizeTrackWhenEmpty": 0,
            "dumpLeaderboards": 1, "dumpEntryList": 0, "ignorePrematureDisconnects": 1,
            "latencyStrategy": 0, "configVersion": 1},
        "event": {"track": track, "ambientTemp": 24, "cloudLevel": 0.3, "rain": 0.1,
                  "weatherRandomness": 2, "configVersion": 1, "sessions": [
                      {"hourOfDay": 10, "dayOfWeekend": 2, "timeMultiplier": 1, "sessionType": "Q", "sessionDurationMinutes": 15},
                      {"hourOfDay": 14, "dayOfWeekend": 3, "timeMultiplier": 1, "sessionType": "R", "sessionDurationMinutes": 60}]},
        "eventRules": {"mandatoryPitstopCount": 1, "tyreSetCount": 4},
        "assistRules": {"stabilityControlLevelMax": 0, "disableAutosteer": 1},
        "entrylist": {"forceEntryList": 0, "entries": [
            {"drivers": [{"firstName": prefix.title(), "lastName": "Driver", "shortName": "DRV",
                          "driverCategory": 2, "playerID": steam(slots)}],
             "raceNumber": slots, "forcedCarModel": 3, "isServerAdmin": admin, "customCar": "team.json"}]},
        "bop": {"entries": [{"track": track, "carModel": 3, "ballastKg": 10, "restrictor": 2}]},
    }


def put_json(path: Path, value: object) -> None:
    """Write JSON the way the app does (UTF-16LE with BOM)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\ufeff" + json.dumps(value, indent=2, ensure_ascii=False)).encode("utf-16-le"))


def preset(slug: str, name: str, label: str, cfg: dict) -> None:
    put_json(DATA / "presets" / f"{slug}.json", {
        "name": name, "label": label, "configs": cfg,
        "created_at": "2026-01-02T03:04:05", "updated_at": "2026-01-02T03:04:05"})


def load_feature(feature: str):
    path = ROOT / "docs/qa_fixtures" / f"{feature}.py"
    if not path.is_file():
        known = ", ".join(sorted(p.stem for p in path.parent.glob("*.py"))) or "none"
        sys.exit(f"No test data named '{feature}'. Available: {known}")
    spec = importlib.util.spec_from_file_location(f"qa_fixtures_{feature}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seed(feature: str) -> None:
    QA.mkdir(exist_ok=True)
    (QA / ".gitignore").write_text("*\n")

    sys.path.insert(0, str(ROOT))
    from app.auth import AuthManager  # standard library only
    AuthManager(DATA).set_password(USER, PASSWORD)

    # Live server: Monza, GT4, one admin entry.
    for name, value in configs("LIVE", "monza", "GT4", 1, 17, 9500).items():
        put_json(DATA / "cfg" / f"{name}.json", value)
    (DATA / "log").mkdir(parents=True, exist_ok=True)
    (DATA / "log" / "server.log").write_text("1000: 0 client(s) online\n")

    # One saved preset: Spa, GT3, one admin entry.
    preset("source", "source", "Source Preset", configs("SECRET", "spa", "GT3", 1, 23, 9700))

    FIXTURES.mkdir(parents=True, exist_ok=True)
    (QA / "feature").write_text(feature)
    if feature:
        load_feature(feature).seed(sys.modules[__name__])


# ---------- fake Docker (runs in its own process) ----------
def new_container() -> None:
    Container(name=CONTAINER, real=True).save(GAME)


def game(what: str, *args: str) -> None:
    if not GAME.is_file():
        sys.exit("Not running. Run start first.")
    box = Container.load(GAME)
    if what == "join" and 1 <= len(args) <= 3:
        print(box.join(args[0], *map(int, args[1:])))
    elif what == "connect" and not args:
        print(box.connect())
    elif what == "leave" and len(args) == 1:
        box.leave(int(args[0]))
    elif what == "say" and len(args) == 1:
        box.say(args[0])
    elif what == "restart" and not args:
        box.stop()
        box.start()
    elif what == "begin" and not args:
        box.begin()
    elif what == "status" and len(args) == 1:
        box.status = args[0]
    elif what == "create" and args in (("on",), ("off",)):
        box.create(tty=args[0] == "on")
    elif what == "forget" and not args:
        box.forget()
    else:
        sys.exit(__doc__)
    box.save(GAME)


def write_current() -> None:
    """What the game does after each start: write the settings that it has read, also when nothing is new."""
    folder = DATA / "cfg" / "current"
    for name in CURRENT:
        try:
            raw = (DATA / "cfg" / f"{name}.json").read_bytes()
            folder.mkdir(exist_ok=True)
            (folder / f"{name}.new").write_bytes(raw)
            os.replace(folder / f"{name}.new", folder / f"{name}.txt")
        except OSError:
            pass  # a check has removed or locked it


def play_game() -> None:
    """Runs beside the fake Docker, whoever has started the game: the app, `game` or a browser step."""
    def run() -> tuple:
        try:
            box = Container.load(GAME)
            return box.id, box.begun, box.status == "running"
        except OSError:
            return ()

    written, seen, since = run(), (), 0.0
    while True:
        now = run()
        if now != seen:
            seen, since = now, time.monotonic()
        if now and now[2] and now[:2] != written[:2] and time.monotonic() - since >= CURRENT_AFTER:
            write_current()
            written = now
        time.sleep(0.1)


def fake_docker() -> None:
    threading.Thread(target=play_game, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code: int, body: dict | None = None) -> None:
            payload = b"" if body is None else json.dumps(body).encode()
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except OSError:
                pass  # the app stopped waiting

        def output(self, raw: bytes, stop: float) -> None:
            """The end of the connection is the end of the output."""
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.docker.raw-stream")
                self.end_headers()
                self.wfile.write(raw[:len(raw) // 2])
                time.sleep(stop)
                self.wfile.write(raw[len(raw) // 2:])
            except OSError:
                pass

        def handle_any(self) -> None:
            mode = (QA / "docker-mode").read_text().strip()
            address = urllib.parse.urlsplit(self.path)
            action = address.path.rsplit("/", 1)[-1]
            if self.command == "POST":
                with open(QA / "docker.log", "a") as f:
                    f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} mode={mode} {self.command} {self.path}\n")
            if mode == "hang" or mode == "slow" and self.command == "POST":
                time.sleep(60)  # longer than the app waits
                return self.reply(204)
            if mode == "slow-ok" and self.command == "POST":
                time.sleep(20)  # then answers as in mode ok
            if mode == "missing":
                return self.reply(404, {"message": f"No such container: {CONTAINER}"})
            if mode == "fail" and self.command == "POST":
                return self.reply(500, {"message": "QA: simulated Docker failure"})
            box = Container.load(GAME)
            if self.command == "GET" and action == "logs":
                if mode == "no-output":
                    return self.reply(501, {"message": "configured logging driver does not support reading"})
                asked = dict(urllib.parse.parse_qsl(address.query))
                return self.output(box.output(float(asked.get("since", 0)), asked.get("tail", "all")),
                                   5 if mode == "stall" else 0)
            if self.command == "GET":
                return self.reply(200, box.details())
            box.stop()
            if action != "stop":
                box.start()
            box.save(GAME)
            return self.reply(204)

        do_GET = do_POST = handle_any

        def log_message(self, *args: object) -> None:
            pass

    class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
        daemon_threads = True

        def get_request(self):
            conn, _ = super().get_request()
            return conn, ("docker", 0)

    Server(str(SOCK), Handler).serve_forever()


# Shell helpers for the test plan: `. .qa/env.sh` (works in bash and zsh).
ENV_SH = """\
QA='{qa}'
U='{url}'
# q ARGS...            curl, signed in
q() {{ curl -s -b "$QA/cookies.txt" "$@"; }}
# code ARGS...         HTTP status only
code() {{ q -o /dev/null -w '%{{http_code}}' "$@"; }}
# imp FIXTURE NAME [curl args]   import a fixture; prints the status, body goes to $QA/out.json
imp() {{ _f=$1; _n=$2; shift 2; q -o "$QA/out.json" -w '%{{http_code}}' -F "file=@\\"$QA/fixtures/$_f\\"" --form-string "name=$_n" "$@" "$U/api/presets/import"; }}
# t ID EXPECTED ACTUAL           print PASS or FAIL
t() {{ if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$2], got [$3]"; fi; }}
# live                 fingerprint of the live config files
live() {{ cat "$QA"/data/cfg/*.json | shasum | cut -c1-12; }}
"""


# ---------- processes ----------
def alive(kind: str) -> int | None:
    """PID recorded for `kind`, if that process is really ours and running."""
    try:
        pid = int((QA / f"{kind}.pid").read_text())
    except (OSError, ValueError):
        return None
    # Check the command line too: after a reboot the PID may belong to someone else.
    cmd = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    marker = "_fake_docker" if kind == "docker" else "app.main:app"
    return pid if marker in cmd else None


def spawn(kind: str, cmd: list[str], env: dict[str, str] | None = None) -> None:
    with open(QA / f"{kind}-output.log", "ab") as out:
        p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                             stdout=out, stderr=out, start_new_session=True)
    (QA / f"{kind}.pid").write_text(str(p.pid))


def find_python() -> str | None:
    options = [os.environ.get("QA_PYTHON"), ROOT / ".venv/bin/python"]
    git = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         cwd=ROOT, capture_output=True, text=True)
    if git.returncode == 0:  # in a git worktree, borrow the main checkout's .venv
        options.append(Path(git.stdout.strip()).parent / ".venv/bin/python")
    for option in options:
        if option and Path(option).exists():
            return str(option)
    return None


def use_app_python() -> None:
    """Restart the running script on the app's Python; the system python3 may be too old."""
    pid = str(os.getpid())
    python = find_python()
    # The restart keeps the process id, so a matching id means it already happened.
    # Child processes inherit the variable but have their own id.
    if python and os.environ.get("QA_RESTARTED") != pid:
        os.environ["QA_RESTARTED"] = pid
        os.execv(python, [python, os.path.abspath(sys.argv[0]), *sys.argv[1:]])


def python_for_app() -> str:
    python = find_python()
    if python:
        return python
    sys.exit("No Python environment found. Create it with:\n"
             "  /opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt")


def login() -> None:
    """Sign in and leave a cookie file for `curl -b`."""
    jar = http.cookiejar.MozillaCookieJar(str(QA / "cookies.txt"))
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    form = urllib.parse.urlencode({"username": USER, "password": PASSWORD}).encode()
    opener.open(f"{URL}/login", form, timeout=10).close()
    if not any(c.name == "acc_session" for c in jar):
        print("Note: could not sign in as admin/admin (password changed?). Run reset to restore it.")
    jar.save(ignore_discard=True)


def current_feature() -> str:
    try:
        return (QA / "feature").read_text().strip()
    except OSError:
        return ""


def start(feature: str | None = None) -> None:
    if feature is not None and feature != current_feature():
        return reset(feature)
    if alive("app") and alive("docker"):
        return status()
    stop(quiet=True)
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"Port {PORT} is used by another program. Choose another, e.g. QA_PORT=8391 "
                     "(set it for every command).")
    if not DATA.is_dir():
        seed(current_feature())
    (QA / "docker-mode").write_text("ok")
    if not GAME.is_file() or Container.load(GAME).status != "running":
        new_container()
    spawn("docker", [sys.executable, str(Path(__file__).resolve()), "_fake_docker"])
    env = {**os.environ, "ACC_DATA_DIR": str(DATA), "ACC_CONFIG_DIR": str(DATA / "cfg"),
           "DOCKER_SOCKET": str(SOCK), "ACC_DOCKER_CONTAINER": CONTAINER,
           "PYTHONDONTWRITEBYTECODE": "1"}
    spawn("app", [python_for_app(), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)], env)
    ready = False
    deadline = time.time() + 20
    while not ready and time.time() < deadline:
        time.sleep(0.2)
        try:
            urllib.request.urlopen(f"{URL}/login", timeout=2).close()
            ready = SOCK.exists()
        except OSError:
            if not alive("app"):
                break
    if not (ready and alive("app") and alive("docker")):
        tail = "\n".join((QA / "app-output.log").read_text(errors="replace").splitlines()[-25:])
        stop(quiet=True)
        sys.exit(f"The test copy did not start. Last output:\n{tail}")
    login()
    (QA / "env.sh").write_text(ENV_SH.format(qa=QA, url=URL))
    status()


def stop(quiet: bool = False) -> None:
    for kind in ("app", "docker"):
        pid = alive(kind)
        if pid:
            os.kill(pid, signal.SIGTERM)
            for _ in range(50):
                if not alive(kind):
                    break
                time.sleep(0.1)
            else:
                os.kill(pid, signal.SIGKILL)
        if QA.is_dir():
            (QA / f"{kind}.pid").unlink(missing_ok=True)
    for path in (SOCK, SOCK_OFF):
        path.unlink(missing_ok=True)
    if not quiet:
        print("Stopped. Data kept in .qa/data")


def reset(feature: str | None = None) -> None:
    feature = current_feature() if feature is None else feature
    if feature:
        load_feature(feature)  # fail before deleting anything
    stop(quiet=True)
    for path in (DATA, FIXTURES):
        shutil.rmtree(path, ignore_errors=True)
    for name in ("docker.log", "app-output.log", "docker-output.log", GAME.name):
        (QA / name).unlink(missing_ok=True)
    QA.mkdir(exist_ok=True)
    (QA / "feature").write_text(feature)
    start()


def status() -> None:
    if not alive("app"):
        print("Not running")
        return
    print(f"Running    {URL}  (sign in: {USER} / {PASSWORD})")
    if os.environ.get("QA_QUIET"):
        return
    print(f"Test data  {current_feature() or 'base only'}\n"
          f"Code       {ROOT}\n"
          f"Data       {DATA}\n"
          f"Fixtures   {FIXTURES}\n"
          f"Helpers    . {QA / 'env.sh'}  (signed-in curl and PASS/FAIL functions)\n"
          f"App log    {QA / 'app-output.log'}\n"
          f"Docker     fake, mode={(QA / 'docker-mode').read_text().strip()}, requests in {QA / 'docker.log'}")


def docker(mode: str) -> None:
    if mode not in MODES:
        sys.exit(f"MODE must be one of: {', '.join(MODES)}")
    if not alive("docker"):
        sys.exit("Not running. Run start first.")
    # Renaming keeps the listening socket alive but hides it from the app.
    if mode == "none" and SOCK.exists():
        SOCK.rename(SOCK_OFF)
    elif mode != "none" and SOCK_OFF.exists():
        SOCK_OFF.rename(SOCK)
    (QA / "docker-mode").write_text(mode)
    print(f"Fake Docker mode: {mode}")


def known_start() -> str:
    """Restart the game server through the app and wait until the app knows, for every file, what the game
    has read: 5 seconds after it first saw cfg/current/ written, which can be up to 5 seconds late, because
    it looks only every 5 seconds until it has noticed the start. Nothing to do if that is so already and the
    saved settings are those of the start. Returns the state that the app reports, or why there is none."""
    jar = http.cookiejar.MozillaCookieJar(str(QA / "cookies.txt"))
    jar.load(ignore_discard=True)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def ask(path: str, body: dict | None = None) -> str:
        request = urllib.request.Request(URL + path, body and json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with opener.open(request, timeout=20) as r:
                return str(json.load(r).get("settings", {}).get("state", "no settings in the answer"))
        except urllib.error.HTTPError as e:
            return f"HTTP {e.code}"
        except ValueError:
            return "not an answer of the app"

    def settled() -> bool:
        started = dt.datetime.fromisoformat(Container.load(GAME).started).timestamp()
        try:
            written = (DATA / "cfg/current/configuration.txt").stat().st_mtime
        except OSError:
            return False
        return started < written < time.time() - 12  # 5 + 5, a last look within a second, and one to spare

    state = ask("/api/running")
    if state.startswith(("HTTP", "no")) or state == "live" and settled():
        return state
    ask("/api/docker", {"action": "restart"})
    deadline = time.time() + 25
    while not settled() and time.time() < deadline:
        time.sleep(0.2)
    return ask("/api/running")


def clean() -> None:
    stop(quiet=True)
    shutil.rmtree(QA, ignore_errors=True)
    print("Stopped and removed .qa/")


def main() -> None:
    args = sys.argv[1:]
    simple = {"start": start, "stop": stop, "reset": reset, "status": status, "clean": clean,
              "restart": lambda: (stop(quiet=True), start()), "_fake_docker": fake_docker,
              "known": lambda: print(known_start())}
    if len(args) == 1 and args[0] in simple:
        simple[args[0]]()
    elif len(args) == 2 and args[0] in ("start", "reset"):
        simple[args[0]](args[1])
    elif len(args) == 2 and args[0] == "docker":
        docker(args[1])
    elif len(args) >= 2 and args[0] == "game":
        game(*args[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    use_app_python()
    main()
