"""For group H of docs/first-sign-in-test-plan.md: a session keeps sending while another one
makes the first password change. Use it with a running test copy:

    python3 docs/qa_fixtures/ended_session.py CHANGES CONNECTIONS...

Repeats the change CHANGES times for each number of connections and prints how often a request
of the ended session got through. The first connection reads the settings, the second restarts
the game server (the fake one), and so on in turn. Deletes .qa/data/auth.json: reset afterwards.
"""
import http.client
import json
import os
import sys
import threading
import urllib.parse
from pathlib import Path

QA = Path(__file__).resolve().parent.parent.parent / ".qa"
AUTH, DOCKER_LOG = QA / "data/auth.json", QA / "docker.log"
PORT = int(os.environ.get("QA_PORT", "8390"))
JSON = {"Content-Type": "application/json"}
SENT = (("GET", "/api/config", None), ("POST", "/api/docker", json.dumps({"action": "restart"})))


def ask(conn, method, path, body=None, headers=None):
    conn.request(method, path, body, headers or {})
    r = conn.getresponse()
    r.read()
    return r


def connect():
    return http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)


def sign_in():
    r = ask(connect(), "POST", "/login", urllib.parse.urlencode({"username": "admin", "password": "admin"}),
            {"Content-Type": "application/x-www-form-urlencoded"})
    if r.headers["location"] != "/new-password":
        sys.exit(f"signing in led to {r.headers['location']}, not to the new page")
    return {"Cookie": r.headers["set-cookie"].split(";")[0]}


def one_change(connections):
    """The statuses that each connection of the ended session got."""
    AUTH.unlink(missing_ok=True)
    staying, ended = sign_in(), sign_in()
    done, sending = threading.Event(), threading.Barrier(connections + 1)
    got = [[] for _ in range(connections)]

    def keep_sending(n):
        conn = connect()
        method, path, body = SENT[n % 2]
        got[n].append(ask(conn, method, path, body, {**JSON, **ended}).status)
        sending.wait()
        last = False
        while not last:  # once more after the change
            last = done.is_set()
            got[n].append(ask(conn, method, path, body, {**JSON, **ended}).status)
        conn.close()

    threads = [threading.Thread(target=keep_sending, args=(n,)) for n in range(connections)]
    for t in threads:
        t.start()
    sending.wait()
    changed = ask(connect(), "POST", "/api/auth/first-password",
                  json.dumps({"new_password": "SECRET-first", "confirm_password": "SECRET-first"}), {**JSON, **staying})
    done.set()
    for t in threads:
        t.join()
    if changed.status != 200:
        sys.exit(f"the change was answered with {changed.status}")
    return got


def restarts():
    return DOCKER_LOG.read_text().count("/restart") if DOCKER_LOG.is_file() else 0


def main():
    changes = int(sys.argv[1])
    for connections in map(int, sys.argv[2:]):
        before, through, sent = restarts(), 0, 0
        for _ in range(changes):
            got = one_change(connections)
            sent += sum(map(len, got))
            through += any(status != 401 for each in got for status in each)
        print(f"{connections} connections: got through in {through} of {changes} changes, "
              f"{restarts() - before} restarts", flush=True)
        print(f"  {sent} requests sent", file=sys.stderr)


if __name__ == "__main__":
    main()
