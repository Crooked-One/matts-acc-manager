"""Browser steps of docs/connected-drivers-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

NOBODY, STOPPED = "Nobody is on the server.", "The server is not running."
SETUP = "The app cannot show who is online yet."
GONE = "The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above."
UNREADABLE_OUTPUT = ("The app cannot tell who is online, because it cannot read the game container's output. "
                     "The reason is in the container log of ACC Manager.")
SILENT = "ACC Manager does not answer, so this page cannot tell who is online. Trying again…"
BOX = "qa-fake-acc-server"
# What the page shows: the lines under Game container and in the sidebar, the light of each, the card and the panel
SHOWS = """() => { const text = (s) => document.querySelector(s)?.textContent ?? "none";
  const light = (e) => ["ok", "bad", "warn", "idle"].find((k) => e?.classList.contains(k)) ?? "no light";
  const side = document.querySelector("#sidebar-docker-status"), row = side.closest(".status-row") ?? side;
  const card = [...document.querySelectorAll("#live-cards .card")].find((c) => c.querySelector(".label")?.textContent === "Clients Online");
  return [text("#docker-status"), side.textContent, light(document.querySelector("#docker-status .dot")), light(row.querySelector(".dot")),
    card?.querySelector(".value").textContent, card?.querySelector(".sub").textContent, text("#clients-list")]; }"""


def follows(b, what: str, want: list, seconds: int = 10) -> None:
    """The page shows this within so many seconds, without a click. Long texts are compared from their beginning."""
    def cut() -> list:
        return [str(got)[:len(expected)] if len(expected) > 30 or expected == "docker socket not found" else got
                for got, expected in zip(b.page.evaluate(SHOWS), want)]
    for _ in range(seconds * 5):
        if cut() == want:
            break
        b.page.wait_for_timeout(200)
    b.t(what, want, cut())


@step("W2", "Each state with its texts and lights")
def w2(b):
    b.expected_errors = ["ERR_INTERNET_DISCONNECTED"]
    b.seed("connected_drivers")
    running, unknown = [f"{BOX}: Running", "Server Running", "ok", "ok"], ["—", "Unknown"]
    b.open("dashboard")
    follows(b, "running", [*running, "0", "Live", NOBODY])
    b.game("status", "paused")
    follows(b, "paused", [f"{BOX}: Paused", "Server Stopped", "bad", "bad", "0", "Server Not Running", STOPPED])
    b.game("status", "running")
    follows(b, "running again", [*running, "0", "Live", NOBODY])
    b.game("create", "off")
    follows(b, "no TTY", [*running, "—", "Setup Needed, See Connected Drivers", SETUP])
    b.game("create", "on")
    follows(b, "a TTY", [*running, "0", "Live", NOBODY])
    # What is known stays for up to 15 seconds.
    b.docker("none")
    follows(b, "no Docker", ["docker socket not found", "Status Unknown", "warn", "warn", *unknown, GONE], 25)
    b.docker("no-output")
    follows(b, "no output", [*running, *unknown, UNREADABLE_OUTPUT], 25)
    b.docker("ok")
    follows(b, "Docker is back", [*running, "0", "Live", NOBODY])
    b.context.set_offline(True)
    follows(b, "no answer from the app", ["⚠ Failed to fetch", "Status Unavailable", "no light", "warn", *unknown, SILENT], 25)
    b.context.set_offline(False)
    follows(b, "the page carries on by itself", [*running, "0", "Live", NOBODY])


@step("W13", "The four buttons, with a driver online")
def w13(b):
    b.seed("connected_drivers")
    running, stopped = [f"{BOX}: Running", "Server Running", "ok", "ok"], [f"{BOX}: Exited", "Server Stopped", "bad", "bad"]
    b.open("dashboard")
    for button, sent, after in (("Stop", "stop", [*stopped, "0", "Server Not Running", STOPPED]),
                                ("Start", "start", [*running, "0", "Live", NOBODY]),
                                ("Restart", "restart", [*running, "0", "Live", NOBODY]),
                                ("Restart Server", "restart", [*running, "0", "Live", NOBODY])):
        if button != "Start":
            b.game("join", "Jane Doe", 64, 36)
            follows(b, f"{button}: before, Jane is there", [*running, "1", "Live", "Jane Doe#64Ford Mustang GT3"])
        b.page.evaluate("() => { document.querySelector('#toast').textContent = ''; }")  # two of them say the same
        b.page.get_by_role("button", name=button, exact=True).click()
        b.page.wait_for_function("(t) => document.querySelector('#toast').textContent === t", arg=f"{sent} sent to game container")
        b.t(f"{button}: a green message, no dialog", ["ok", 0], [b.toast()[1], b.dialog().count()])
        follows(b, f"{button}: afterwards", after)
