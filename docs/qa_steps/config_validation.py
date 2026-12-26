"""Browser steps of docs/config-validation-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

LABELS = {"settings": "Server", "configuration": "Network", "event": "Race Weekend", "eventRules": "Race Rules",
          "assistRules": "Assists", "entrylist": "Entry List", "bop": "Balance of Performance"}
BROKEN_LINE = '  {"track": "spa" "carModel": 3}'
BROKEN = f'{{"entries": [\n{BROKEN_LINE}\n]}}'
PORT = "must be a whole number from 1 to 65535"
MISSING = "Network — maxConnections: is missing"


def on_disk() -> list:
    """The live files byte for byte, and the names of the backups."""
    backups = DATA / "cfg-backups"
    return [[(p.name, p.read_bytes()) for p in sorted((DATA / "cfg").glob("*.json"))],
            sorted(p.name for p in backups.iterdir()) if backups.is_dir() else []]


def as_json(b, text: str | None = None):
    """Show Advanced JSON, with this text if there is one. Answers the text field."""
    b.button("Advanced JSON").click()
    area = b.body("textarea.editor")
    if text is not None:
        area.fill(text)
    return area


def writes(b) -> list:
    """Every request from now on that is not a GET."""
    seen: list = []
    b.page.on("request", lambda r: r.method != "GET" and seen.append(f"{r.method} {r.url}"))
    return seen


def selected(area) -> str:
    return area.evaluate("(e) => document.activeElement === e ? e.value.slice(e.selectionStart, e.selectionEnd) : 'no focus'")


def line_in_view(area, line: int) -> bool:
    """Whether this line of the text (from 1) is inside the visible part of the field and of the window."""
    return area.evaluate("""(e, line) => { const s = getComputedStyle(e), h = parseFloat(s.lineHeight) || 18, r = e.getBoundingClientRect();
      const top = r.top + e.clientTop + parseFloat(s.paddingTop) + (line - 1) * h - e.scrollTop;
      return top >= Math.max(r.top, 0) && top + h <= Math.min(r.bottom, innerHeight); }""", line)


def problems(b) -> list:
    return b.dialog().locator(".problem-list li").all_text_contents()


def two_wrong_ports(b):
    """F1 up to the dialog. The text also lacks settings of the file, so the question of F12 comes first."""
    b.seed()
    b.open("configuration")
    area = as_json(b, '{"udpPort": true, "tcpPort": "x"}')
    b.answers = [True]
    b.save()
    b.dialog().wait_for()
    return area


@step("F1", "Wrong values in Advanced JSON")
def f1(b):
    b.expected_errors = ["status of 422"]
    b.seed()
    before = on_disk()
    area = two_wrong_ports(b)
    b.t("title", "Not saved", b.title())
    lines = problems(b)
    b.t("both ports are listed", [f"Network — udpPort: {PORT}", f"Network — tcpPort: {PORT}"], [x for x in lines if "Port" in x])
    b.t("footer", 1, b.dialog().get_by_text("Your text is still in the editor.", exact=True).count())
    b.t("focus", "Close", b.focus())
    b.page.keyboard.press("Escape")
    b.dialog().wait_for(state="detached")
    b.t("the text and the note", ['{"udpPort": true, "tcpPort": "x"}', True, "⚠ Not Saved"], [area.input_value(), area.is_visible(), b.beside()])
    b.t("nothing written, no backup", True, on_disk() == before)
    b.open("configuration")
    b.t("reloaded: the old values", ["9500", "9501"], [b.shown("udpPort"), b.shown("tcpPort")])


@step("F2", "Text that is not JSON")
def f2(b):
    b.seed()
    b.open("configuration")
    sent = writes(b)
    for what, text, line in (("one line", '{"udpPort": 9201,,}', '{"udpPort": 9201,,}'),
                             ("the third of five lines", '{\n  "tcpPort": 9202,\n  "udpPort": 9201,,\n  "maxConnections": 40\n}', '  "udpPort": 9201,,')):
        area = as_json(b, text)
        b.button("Save").click()
        b.page.wait_for_function("() => document.querySelector('#toast').classList.contains('err')")
        said = b.toast()
        b.ok(f"{what}: the toast", said[0].startswith("Invalid JSON") and said[1] == "err", said)
        b.t(f"{what}: the line with ,, is selected", line, selected(area))
        b.page.wait_for_function("() => document.querySelector('#toast').classList.contains('hidden')")  # also time for a request
    b.t("no request is sent", [], sent)


@step("F3", "A live file that is not valid JSON")
def f3(b):
    b.expected_errors = ["status of 422"]
    b.write("bop", BROKEN)
    b.open("bop")
    box = b.body(".repair-warning")
    b.ok("the warning", box.text_content().startswith("bop.json is not valid JSON: Expecting ',' delimiter (line 2, column 19). Fix the text below and save"), box.text_content())
    area = b.body("textarea.editor")
    b.t("Advanced JSON is open with the text of the file", [True, BROKEN], [area.is_visible(), area.input_value()])
    b.t("line 2 is selected and in view", [BROKEN_LINE, True], [selected(area), line_in_view(area, 2)])
    b.t("Form is disabled", True, b.button("Form").is_disabled())
    b.page.wait_for_timeout(4000)  # longer than a toast
    b.t("the warning stays", True, box.is_visible())
    good = '  {"track": "spa", "carModel": 3},\n'
    b.write("bop", '{"entries": [\n' + good * 150 + BROKEN_LINE + "\n]}")
    b.open("bop")
    b.t("line 152 of a long file is selected and in view", [BROKEN_LINE, True], [selected(area), line_in_view(area, 152)])


@step("F4", "Repair it")
def f4(b):
    b.expected_errors = ["status of 422"]
    b.write("bop", BROKEN)
    b.open("bop")
    area = b.body("textarea.editor")
    at = BROKEN.index(' "carModel"')
    area.evaluate("(e, at) => { e.focus(); e.setSelectionRange(at, at); }", at)
    b.page.keyboard.type(",")
    b.save()
    b.t("saved", ["bop saved", "ok"], b.toast())
    rows = b.body("#bop-table tbody tr")
    rows.first.wait_for()
    track = rows.locator('[data-role="track"]')
    b.t("the normal form with one Spa row", [1, "Spa", True], [rows.count(), b.shown(track), track.is_visible()])
    b.t("no warning, Form can be used, text hidden", [[], True, False], [b.above(), b.button("Form").is_enabled(), area.is_visible()])
    b.t("the file", {"entries": [{"track": "spa", "carModel": 3}]}, b.read("bop"))


@step("F9", "200 problems")
def f9(b):
    b.expected_errors = ["status of 422"]
    b.seed()
    b.open("bop")
    before = on_disk()
    as_json(b, json.dumps({"entries": [{"track": 1, "carModel": 3, "ballastKg": 0, "restrictor": 0}] * 200}))
    b.button("Form").click()
    b.t("the form has 200 rows", [200, True], [b.body("#bop-table tbody tr").count(), b.body("#bop-table").is_visible()])
    b.save()
    b.dialog().wait_for()
    lines = problems(b)
    b.t("50 problems, then the number of the others", [51, "…and 150 more"], [len(lines), lines[-1]])
    b.ok("the lines are about the tracks", all(x.startswith("Balance of Performance — ") and "track" in x for x in lines[:-1]), lines[0])
    box = b.dialog().locator(".problem-list")
    b.t("the list scrolls to its end, the dialog does not", [True, True, 0], box.evaluate(
        "(e) => { const d = e.closest('dialog'); e.scrollTo(0, e.scrollHeight); return [e.scrollTop > 0, e.lastChild.getBoundingClientRect().bottom <= e.getBoundingClientRect().bottom + 1, d.scrollHeight - d.clientHeight]; }"))
    frame, listed, close = b.dialog().bounding_box(), box.bounding_box(), b.dialog().get_by_role("button", name="Close").bounding_box()
    b.ok("the list and Close are inside the dialog, and it is on the screen", 0 <= frame["y"] <= listed["y"] and listed["y"] + listed["height"] <= close["y"]
         and close["y"] + close["height"] <= frame["y"] + frame["height"] <= 800, [frame, listed, close])
    b.t("nothing written, no backup", True, on_disk() == before)


@step("F10", "The dialog of F1 on a phone")
def f10(b):
    b.expected_errors = ["status of 422"]
    b.size(375)
    two_wrong_ports(b)
    frame = b.dialog().bounding_box()
    b.ok("fits the screen", frame["x"] >= 0 and frame["x"] + frame["width"] <= 375 and frame["y"] >= 0 and frame["y"] + frame["height"] <= 800, frame)
    b.t("nothing sideways", [0, 0], b.sideways())
    b.t("both ports are listed", 2, len([x for x in problems(b) if PORT in x]))
    # The parts of a text that wraps are on several lines, each inside the list.
    lines = b.dialog().locator(".problem-list li").evaluate_all("""(all) => all.map((li) => { const r = document.createRange(); r.selectNodeContents(li);
      const box = li.parentElement.getBoundingClientRect(), parts = [...r.getClientRects()];
      return [new Set(parts.map((x) => Math.round(x.bottom))).size, parts.every((x) => x.right <= box.right + 1)]; })""")
    b.ok("long lines wrap", lines and lines[0][0] > 1 and all(inside for _, inside in lines), lines)
    close = b.dialog().get_by_role("button", name="Close")
    r = close.bounding_box()
    b.ok("Close is on the screen", r["y"] >= 0 and r["y"] + r["height"] <= 800 and r["x"] + r["width"] <= 375, r)
    b.choose("Close")


@step("F11", "Save every form without changes")
def f11(b):
    b.seed()
    for name, label in LABELS.items():
        b.open(name)
        b.save()
        b.t(f"{label}: saved, no dialog, no question", ["Saved ✓", [f"{name} saved", "ok"], 0, []], [b.beside(), b.toast(), b.dialog().count(), b.questions])


@step("F12", "Settings deleted in Advanced JSON")
def f12(b):
    b.expected_errors = ["status of 422"]
    b.seed()
    b.open("configuration")
    area = as_json(b)
    whole = area.input_value()
    line = re.search(r'^ *"maxConnections".*\n', whole, re.M)[0]
    without_lan = re.sub(r'^ *"lanDiscovery".*\n', "", whole, flags=re.M)
    text = without_lan.replace(line, "")
    area.fill(text)
    before, sent = on_disk(), writes(b)

    def asked() -> list:
        """The settings that the last question names, and its end."""
        found = re.search(r": (.+)\. (Save anyway\?)$", b.questions[-1])
        return [sorted(found[1].split(", ")), found[2]] if found else [b.questions[-1]]

    b.answers = [False]
    b.save()
    b.t("the question names both", [1, ["lanDiscovery", "maxConnections"], "Save anyway?"], [len(b.questions), *asked()])
    b.page.wait_for_timeout(300)  # for a request that should not come
    b.t("Cancel: nothing is sent, the text stays", [[], text, True], [sent, area.input_value(), on_disk() == before])
    b.answers = [True]
    b.save()
    b.dialog().wait_for()
    lines = problems(b)
    b.t("OK: title and one line", ["Not saved", 1, True], [b.title(), len(lines), lines[0].startswith(MISSING)])
    b.t("OK: refused, nothing written", True, on_disk() == before)
    b.choose("Close")
    area.fill(without_lan)
    b.answers = [True]
    b.save()
    b.t("with maxConnections: the question names only lanDiscovery", [3, ["lanDiscovery"], "Save anyway?"], [len(b.questions), *asked()])
    b.t("saved", ["Saved ✓", ["configuration saved", "ok"]], [b.beside(), b.toast()])
    b.t("the file", {k: v for k, v in LIVE["configuration"].items() if k != "lanDiscovery"}, b.read("configuration"))


@step("F13", "A live file with a wrong value")
def f13(b):
    b.write("event", {**LIVE["event"], "ambientTemp": "hot"})
    b.open("event")
    warnings = b.body(".repair-warning")
    b.t("a warning above the form", [1, True], [len(b.above()), warnings.is_visible()])
    b.t("lists the setting", ["Race Weekend — ambientTemp: must be a number"], warnings.locator("li").all_text_contents())
    b.t("the form is shown, with the other values", ["Monza", True], [b.shown("track"), b.field("track").is_visible()])
    b.field("track").select_option(label="Spa")
    b.field("ambientTemp").fill("25")
    b.save()
    b.t("saved", ["event saved", "ok"], b.toast())
    b.t("loaded again without the warning", [[], 0, "25", "Spa"], [b.above(), warnings.count(), b.shown("ambientTemp"), b.shown("track")])
    b.t("the file", [25, "spa"], [b.read("event")[k] for k in ("ambientTemp", "track")])


@step("F15", "Preview while a live file cannot be read")
def f15(b):
    b.seed()
    b.write("bop", BROKEN)
    qa_server.preset("with-bop", "with-bop", "With BoP", {"event": {**LIVE["event"], "track": "spa"},  # like the test data
           "bop": {"entries": [{"track": "spa", "carModel": 3, "ballastKg": 5, "restrictor": 0}]}})
    b.open("presets")
    card = b.card("With BoP")
    b.press("With BoP", "Preview")
    card.locator(".diff-section").first.wait_for()
    # The lines below each heading, without the number of changes at the end.
    parts = card.locator(".preview").evaluate("""(box) => { const out = {}; let head;
      for (const e of box.children) { if (e.className === "diff-section") out[head = e.textContent] = []; else if (head && !e.matches(".diff-note")) out[head].push(e.textContent); } return out; }""")
    b.t("both parts are there", ["Balance of Performance", "Race Weekend"], sorted(parts))
    bop = " ".join(parts.get("Balance of Performance", []))
    b.ok("the BoP part: the file cannot be read, applying will be refused",
         "bop.json is not valid JSON" in bop and "Applying this preset will be refused until the file is fixed." in bop, bop)
    b.t("the BoP part says nothing else", 1, len(parts.get("Balance of Performance", [])))
    track = [x for x in parts.get("Race Weekend", []) if x.startswith("Track")]
    b.ok("the Race Weekend part lists its change", len(track) == 1 and re.search(r"Monza.*→.*Spa", track[0]), parts)
