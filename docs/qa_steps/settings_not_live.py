"""Browser steps of docs/settings-not-live-test-plan.md, section 4. Run them with docs/qa_browser.py.

W1 to W5 and W7 to W9 get the answers about the server and its settings from here, so that every state can be
shown at once. W6 uses the app itself."""
from qa_browser import *

LIST, APPLY, ALL, CLOSE = "Changes Not Live Yet", "Restart and Apply", "Restore Running Settings", "Close"
RESTART_SERVER, REVIEW = "Restart Server", "Review and Restart"
WIDTHS = (1280, 760, 375, 320)


def rows(section: str, *changes, **more) -> dict:
    """One section of the list, as the app answers it."""
    return {"section": section, "kind": "changed", "count": len(changes), "broken": False, "restore": True, "values": True, "by_app": True,
            "rows": [{"key": k, "before": x, "now": y} for k, x, y in changes], **more}


SLOTS, TRACK = rows("settings", ("maxCarSlots", 24, 30)), rows("event", ("track", "monza", "spa"))


def answer(status: str = "running", state: str = "live", why=None, *sections, docker=None) -> dict:
    docker = docker or {"ok": True, "container": "game", "status": status, "running": status in ("running", "paused", "restarting")}
    who = {"state": "online", "clients": 2, "drivers": []} if status == "running" and docker["ok"] else {"state": "stopped" if docker["ok"] else "unreachable"}
    settings = {"state": state, "why": why, "count": sum(s["count"] for s in sections), "changed": [s["section"] for s in sections if s["count"]],
                "unclear": [], "broken": [], "list": list(sections), "seen": "qa-list"}
    return {**who, "docker": docker, "settings": settings, "age": 0}


def waiting(*sections) -> dict:
    return answer("running", "waiting", None, *sections)


class World:
    """What the page is told. `now` can change while the page is open: the page asks every 5 seconds."""

    def __init__(self, b, now) -> None:
        self.now, self.sent = now, []
        b.context.route(re.compile(r"/api/(live/status|live/drivers|running|running/restart|running/restore|docker)$"), self.reply)
        b.context.route(re.compile(r"/api/config/\w+/save$"), self.saved)

    def reply(self, route) -> None:
        path = route.request.url.split("/api/")[1]
        if route.request.method == "POST":
            self.sent.append(path)
            sent = route.request.post_data_json
            result = {"restored": sent["sections"], "live": self.now} if path == "running/restore" else {"ok": True, "action": "restart"}
            return route.fulfill(json=result)
        if self.now is None:
            return route.abort()
        route.fulfill(json=self.now)

    def saved(self, route) -> None:
        answered = route.fetch()
        route.fulfill(response=answered, json={**answered.json(), "live": self.now})


def shows(b, text: str, seconds: int = 12) -> None:
    """Wait until the second line of the block says this. Without it the step cannot go on."""
    for _ in range(seconds * 10):
        found = b.page.evaluate("() => document.querySelector('#sidebar-settings-status')?.textContent ?? 'no such line'")
        if found == text:
            return
        b.page.wait_for_timeout(100)
    raise AssertionError(f"the line says {found!r} instead of {text!r}")


def block(b):
    return b.page.locator("#status-block")


def restart_server(b):
    return b.page.locator(".sidebar .restart-btn")


def in_dialog(b, name: str):
    return b.dialog().get_by_role("button", name=name, exact=True)


def closed(b) -> None:
    """Until the dialog is gone. The page moves the focus only when it takes the element away."""
    b.page.locator("dialog").wait_for(state="detached")


def open_list(b) -> None:
    """Open the dialog and wait for its content: the list, or the reason why there is none. Close is there before that."""
    block(b).click()
    in_dialog(b, CLOSE).wait_for()
    b.dialog().get_by_text("Checking the server…").wait_for(state="detached")


def has_focus(b) -> str:
    """The name of what has the focus. Save says in which tab it is."""
    return b.page.evaluate("""() => { const a = document.activeElement, tab = a.closest("[id^=body-]");
      if (a === document.body) return "nothing";
      if (a.matches(".live-list")) return "the list";
      return (a.getAttribute("aria-label") || a.textContent) + (tab && a.isConnected ? " in " + tab.id : ""); }""")


# Places of everything in the header and the sidebar's bottom, and what is cut or wraps
PLACES = """() => { const r = (e) => { const x = e.getBoundingClientRect(); return { left: x.left, top: x.top, right: x.right, bottom: x.bottom, width: x.width, height: x.height }; };
  const text = (e) => { const all = document.createRange(); all.selectNodeContents(e); return r(all); };
  const s = document.querySelector("#status-block"), rows = [...s.querySelectorAll(".status-row")];
  return { block: r(s), restart: r(document.querySelector(".sidebar .restart-btn")), brand: text(document.querySelector(".brand strong")),
    nav: r(document.querySelector("#nav")), lights: rows.map((x) => r(x.querySelector(".dot"))), texts: rows.map((x) => text(x.lastElementChild)),
    cut: [s, ...s.querySelectorAll("*")].filter((e) => getComputedStyle(e).display !== "inline" && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)).length,
    sideways: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }"""


def overlap(x: dict, y: dict) -> bool:
    return x["left"] < y["right"] and y["left"] < x["right"] and x["top"] < y["bottom"] and y["top"] < x["bottom"]


@step("W1", "The block in every state and width")
def w1(b):
    b.expected_errors = ["Failed to load resource"]
    states = {
        "live": (answer(), "Saved Settings Are Live"),
        "waiting": (waiting(SLOTS, TRACK), "2 Changes Not Live"),
        "128 changes": (waiting(rows("settings", *[(f"key{i}", 0, 1) for i in range(128)])), "128 Changes Not Live"),
        "cannot tell": (answer("running", "unknown", "start"), "Can't Compare Settings"),
        "stopped": (answer("exited", "stopped"), "Saved Settings Load on Start"),
        "paused": (answer("paused", "unknown", "paused"), "Can't Compare Settings"),
        "no Docker": (answer(state="unknown", why="docker", docker={"ok": False, "error": "x"}), "Can't Compare Settings"),
        "no answer": (None, "Can't Compare Settings"),
    }
    world, seen = World(b, None), {width: [] for width in WIDTHS}
    for state, (now, text) in states.items():
        world.now = now
        b.size(1280)
        b.open("event")
        shows(b, text, 25)
        for width in WIDTHS:
            b.size(width)
            at = b.page.evaluate(PLACES)
            seen[width].append([round(x, 1) for x in (at["lights"][0]["left"], at["texts"][0]["left"], at["block"]["left"], at["block"]["width"], at["block"]["top"])])
            what = f"{state}, {width} px:"
            for part in ("lights", "texts"):
                one, two = at[part]
                b.ok(f"{what} both {part} start at the same place", abs(one["left"] - two["left"]) <= 0.5, [one["left"], two["left"]])
            b.ok(f"{what} the second line is directly below the first", at["texts"][1]["top"] >= at["texts"][0]["bottom"] - 1 and at["texts"][1]["top"] - at["texts"][0]["bottom"] < 8, at["texts"])
            b.t(f"{what} 54 px high, nothing cut, nothing sideways", [54, 0, 0], [round(at["block"]["height"]), at["cut"], at["sideways"]])
            b.t(f"{what} nothing lies over the name, Restart Server or the tabs", [], [x for x in ("brand", "restart", "nav") if overlap(at["block"], at[x])])
            b.ok(f"{what} the name and Restart Server do not overlap", not overlap(at["brand"], at["restart"]), [at["brand"], at["restart"]])
            if width == 1280:
                b.ok(f"{what} as wide as Restart Server, which is below it", abs(at["block"]["width"] - at["restart"]["width"]) <= 1 and at["restart"]["top"] >= at["block"]["bottom"], [at["block"], at["restart"]])
                if state in ("live", "waiting"):
                    b.shot(f"1280-{state}")
    for width in WIDTHS:
        b.t(f"{width} px: nothing moves from state to state", 1, len({tuple(x) for x in seen[width]}))


@step("W2", "The header on a phone")
def w2(b):
    World(b, waiting(SLOTS, TRACK))
    for width in (760, 375, 320):
        b.size(width)
        b.open("event")
        shows(b, "2 Changes Not Live")
        at = b.page.evaluate(PLACES)
        b.ok(f"{width} px: title and Restart Server, the block, the tabs", max(at["brand"]["bottom"], at["restart"]["bottom"]) <= at["block"]["top"] and at["block"]["bottom"] <= at["nav"]["top"],
             [at["brand"]["bottom"], at["restart"]["bottom"], at["block"]["top"], at["block"]["bottom"], at["nav"]["top"]])
        b.ok(f"{width} px: the title and Restart Server are in one row", at["restart"]["top"] < at["brand"]["bottom"] and at["brand"]["top"] < at["restart"]["bottom"], [at["brand"], at["restart"]])
        b.ok(f"{width} px: the block has the full width", width - at["block"]["width"] <= 40, at["block"]["width"])
        b.shot(str(width))


@step("W3", "The dialog in every width, with 51 rows")
def w3(b):
    many = rows("settings", ("maxCarSlots", 24, 30), *[(f"key{i}", f"old {i}", f"new {i}") for i in range(50)])
    world = World(b, waiting(many, TRACK))
    for width in WIDTHS:
        b.size(width)
        b.open("event")
        shows(b, "52 Changes Not Live")
        open_list(b)
        at = b.dialog().evaluate("""(d) => { const r = (e) => { const x = e.getBoundingClientRect(); return { left: x.left, top: x.top, right: x.right, bottom: x.bottom, width: x.width, height: x.height }; };
          const list = d.querySelector(".live-list"), row = [...d.querySelectorAll("tr")].find((x) => x.querySelector("th[scope=row]") && x.querySelector("td[data-c]"));
          return { top: d.scrollTop, over: list.scrollHeight - list.clientHeight, warning: r(d.querySelector(".dialog-warning")), dialog: r(d),
            buttons: [...d.querySelectorAll(".dialog-actions button")].map(r), all: [...d.querySelectorAll("button")].map((x) => x.getBoundingClientRect().height),
            name: r(row.querySelector("th")), values: [...row.querySelectorAll("td")].map(r) }; }""")
        b.t(f"{width} px: opens at its top, nothing sideways", [0, 0], [at["top"], max(b.sideways())])
        b.ok(f"{width} px: the list scrolls in its own frame", at["over"] > 0, at["over"])
        buttons = at["buttons"]
        if width > 760:
            b.ok(f"{width} px: warning and buttons are in view", max(at["warning"]["bottom"], *[x["bottom"] for x in buttons]) <= 800, [at["warning"], buttons])
            b.ok(f"{width} px: name and values side by side", at["values"][0]["left"] >= at["name"]["right"] - 1 and at["values"][1]["left"] >= at["values"][0]["right"] - 1, [at["name"], at["values"]])
        else:
            b.ok(f"{width} px: the name is above its values", all(x["top"] >= at["name"]["bottom"] - 1 for x in at["values"]), [at["name"], at["values"]])
            b.ok(f"{width} px: buttons below each other", all(x["bottom"] <= y["top"] for x, y in zip(buttons, buttons[1:])), buttons)
            b.ok(f"{width} px: every button at least 44 px high", min(at["all"]) >= 44, min(at["all"]))
        b.shot(str(width))
        b.dialog().evaluate("(d) => d.scrollTo(0, d.scrollHeight)")
        end = in_dialog(b, CLOSE).bounding_box()
        b.ok(f"{width} px: the last button can be reached", end["y"] >= 0 and end["y"] + end["height"] <= 800, end)
        b.dialog().locator(".live-list").evaluate("(e) => e.scrollTo(0, e.scrollHeight)")
        last = b.dialog().locator(".live-list tr").last
        b.ok(f"{width} px: the end of the list can be reached", last.evaluate("(e) => e.getBoundingClientRect().bottom <= e.closest('.live-list').getBoundingClientRect().bottom + 1"))
    b.t("nothing was sent", [], world.sent)


@step("W4", "Focus, Tab, Enter and Escape in the dialog")
def w4(b):
    world = World(b, waiting(SLOTS, TRACK))
    b.open("event")
    shows(b, "2 Changes Not Live")
    open_list(b)
    b.t("the focus is on Close", CLOSE, has_focus(b))
    back = []
    for _ in range(5):
        b.page.keyboard.press("Shift+Tab")
        back.append(has_focus(b))
    b.t("backwards from Close", [ALL, APPLY, "Restore Section: Race Weekend", "Restore Section: Server", "the list"], back)
    in_dialog(b, ALL).click()
    b.t("the question, with the focus on Cancel", ["Restore Running Settings?", "Cancel"], [b.title(), has_focus(b)])
    b.page.keyboard.press("Enter")
    b.t("Enter goes back to the list", [LIST, CLOSE], [b.title(), has_focus(b)])
    in_dialog(b, "Restore Section: Server").click()
    b.t("the question for one section", ["Restore Server?", "Cancel"], [b.title(), has_focus(b)])
    b.page.keyboard.press("Escape")
    b.t("Escape goes back to the list", [LIST, CLOSE], [b.title(), has_focus(b)])
    b.page.keyboard.press("Enter")
    closed(b)
    b.t("Enter in the list only closes it", [], world.sent)


@step("W5", "Where the focus is after the dialog")
def w5(b):
    world = World(b, waiting(SLOTS))
    for how, close in (("Close", lambda: in_dialog(b, CLOSE).click()), ("Escape", lambda: b.page.keyboard.press("Escape"))):
        b.open("settings")
        shows(b, "1 Change Not Live")
        b.save()
        for name, opener in (("the block", block(b)), (RESTART_SERVER, restart_server(b)), (REVIEW, b.button(REVIEW))):
            opener.click()
            in_dialog(b, CLOSE).wait_for()
            close()
            closed(b)
            b.ok(f"{how}: back on {name}", opener.evaluate("(e) => e === document.activeElement"), has_focus(b))
    open_list(b)
    world.now = answer()  # the block will no longer be a button
    in_dialog(b, APPLY).click()
    closed(b)
    shows(b, "Saved Settings Are Live")
    b.t("a restart from the block, which is then no button: on Restart Server", [RESTART_SERVER, ["running/restart"]], [has_focus(b), world.sent])


@step("W6", "A restore and a restart from the save message, with the app itself")
def w6(b):
    b.seed()
    b.known_start()
    b.open("settings")
    shows(b, "Saved Settings Are Live")
    before, slots = (DATA / "cfg" / "settings.json").read_bytes(), b.shown("maxCarSlots")
    for again in ("first", "second"):
        b.field("maxCarSlots").fill("9")
        b.save()
        b.t(f"{again} save", GOES_LIVE, b.beside())
        b.button(REVIEW).click()
        in_dialog(b, ALL if again == "first" else "Restore Section: Server").click()
        in_dialog(b, "Restore").click()
        closed(b)
        b.page.wait_for_function("(x) => document.querySelector('#body-settings [data-key=maxCarSlots]')?.value === x", arg=slots)
        b.body(".save-bar").wait_for()
        b.t(f"{again} restore: the focus is on Save of the tab that was loaded again", "Save in body-settings", has_focus(b))
        b.t(f"{again} restore: a message, nothing beside Save", [["Running settings restored: Server", "ok"], "", 0],
            [b.toast(), b.beside(), b.button(REVIEW).filter(visible=True).count()])
        b.t(f"{again} restore: the same file as at the start", True, (DATA / "cfg" / "settings.json").read_bytes() == before)
    b.field("maxCarSlots").fill("9")
    b.save()
    b.button(REVIEW).click()
    in_dialog(b, APPLY).click()
    closed(b)
    b.t("a restart: the focus is on Save", ["Save in body-settings", ["The server is restarting with the saved settings.", "ok"]], [has_focus(b), b.toast()])
    shows(b, "Saved Settings Are Live", 25)
    b.t("then nothing is beside Save, and the focus is still there", ["", "Save in body-settings"], [b.beside(), has_focus(b)])


@step("W7", "The block changes while it has the focus")
def w7(b):
    world = World(b, waiting(SLOTS))
    b.open("event")
    shows(b, "1 Change Not Live")
    block(b).focus()
    b.t("the Tab key can reach it, and it is read as one", "Server Running, 1 Change Not Live", has_focus(b))
    b.page.keyboard.press("Tab")
    b.t("Restart Server comes after it", RESTART_SERVER, has_focus(b))
    b.page.keyboard.press("Shift+Tab")
    world.now = waiting(SLOTS, TRACK)
    shows(b, "2 Changes Not Live")
    b.t("another number: the focus stays", "Server Running, 2 Changes Not Live", has_focus(b))
    world.now = answer("running", "unknown", "start")
    shows(b, "Can't Compare Settings")
    b.t("another state with a button: the focus stays", "Server Running, Can't Compare Settings", has_focus(b))
    world.now = answer()
    shows(b, "Saved Settings Are Live")
    b.t("no button any more: the focus goes to Restart Server", RESTART_SERVER, has_focus(b))
    b.field("ambientTemp").focus()
    world.now = waiting(SLOTS)
    shows(b, "1 Change Not Live")
    b.t("a change while the focus is elsewhere does not move it", "ambientTemp", b.page.evaluate("() => document.activeElement.dataset.key"))
    b.t("the block is not announced when it changes", 0, b.page.locator("#status-block [role=status], #status-block[role=status], #status-block [aria-live], #status-block[aria-live]").count())


@step("W8", "Double clicks")
def w8(b):
    world = World(b, waiting(SLOTS, TRACK))
    b.open("event")
    shows(b, "2 Changes Not Live")
    restart_server(b).dblclick()
    in_dialog(b, CLOSE).wait_for()
    b.t(f"{RESTART_SERVER}: one dialog, nothing sent", [LIST, 1, []], [b.title(), b.dialog().count(), world.sent])
    in_dialog(b, ALL).dblclick()
    b.t(f"{ALL}: the question, nothing sent", ["Restore Running Settings?", []], [b.title(), world.sent])
    world.now = answer()
    in_dialog(b, "Restore").dblclick()
    closed(b)
    b.t("Restore: one request", ["running/restore"], world.sent)
    world.now = waiting(SLOTS)
    shows(b, "1 Change Not Live")
    open_list(b)
    in_dialog(b, APPLY).dblclick()
    closed(b)
    b.t(f"{APPLY}: one request", ["running/restore", "running/restart"], world.sent)


@step("W9", "A save with the keyboard, and the text beside Save")
def w9(b):
    World(b, waiting(SLOTS))
    for width in WIDTHS:
        b.size(width)
        b.open("settings")
        b.button("Save").focus()
        b.page.keyboard.press("Enter")
        b.settled()
        b.t(f"{width} px: saved, the focus is on Save", [GOES_LIVE, "Save in body-settings"], [b.beside(), has_focus(b)])
        b.page.keyboard.press("Tab")
        b.t(f"{width} px: Tab leads to {REVIEW}", f"{REVIEW} in body-settings", has_focus(b))
        r = b.button(REVIEW).bounding_box()
        b.ok(f"{width} px: it is in the window, nothing is sideways", r["x"] >= 0 and r["x"] + r["width"] <= width and max(b.sideways()) == 0, [r, b.sideways()])
        b.shot(str(width))
    b.t("the text is announced", "status", b.body(".save-bar .muted").get_attribute("role"))
    b.page.keyboard.press("Enter")
    in_dialog(b, CLOSE).wait_for()
    b.t(f"Enter on {REVIEW} opens the list", LIST, b.title())
