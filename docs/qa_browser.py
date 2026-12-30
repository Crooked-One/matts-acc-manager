#!/usr/bin/env python3
"""Run the browser steps of a test plan in a real browser, without an agent clicking.

    python3 docs/qa_browser.py stale_save            all steps in docs/qa_steps/stale_save.py
    python3 docs/qa_browser.py stale_save W3 W7      only these
    python3 docs/qa_browser.py stale_save W3 --show  watch it, slowed down
    python3 docs/qa_browser.py stale_save --slow     each answer comes 350 ms late: finds steps that read the page too early

Prints PASS or FAIL for each check, as qa_run.py expects. Pictures go to .qa/shots/: those that a
step takes with shot(), and FAIL-<step>.png, the page as a failed step left it.

The test copy must be running (docs/qa_server.py start). Needs Playwright in .venv:
.venv/bin/pip install -r docs/qa_requirements.txt. It uses the Google Chrome of this computer, or else
Playwright's own browser: .venv/bin/python -m playwright install chromium.

A file with steps:

    from qa_browser import *

    @step("W1", "Save shows the note")
    def w1(b):                            # b: a Browser, signed in, with one page open
        b.write("event", EVENT)           # the live file, without the app
        b.open("event")                   # a fresh page on that tab
        b.save()
        b.t("the note", GOES_LIVE, b.beside())
"""
from __future__ import annotations

import contextlib
import copy
import importlib
import io
import json
import re
import sys
import traceback
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "qa_steps")]
import qa_server  # noqa: E402
from qa_server import DATA, PASSWORD, QA, URL, USER, alive, configs, put_json, use_app_python  # noqa: E402

__all__ = ["step", "Browser", "DATA", "URL", "PASSWORD", "YELLOW", "LIVE", "GOES_LIVE", "PARTLY", "copy", "json", "qa_server", "re"]
SHOTS = QA / "shots"
YELLOW = "rgb(217, 164, 65)"  # the colour of warnings
LIVE = configs("LIVE", "monza", "GT4", 1, 17, 9500)  # the live files of the test data
# Beside Save, while the game server runs. "Saved ✓" is only for a tab that is known to be live: see known_start().
GOES_LIVE = "Saved. Goes live when the server restarts."
PARTLY = "⚠ Partly Saved. What was saved goes live when the server restarts."
NO_SAVE_BAR = ("dashboard", "presets", "results", "account")
SLOW = """() => { const f = window.fetch;
  window.fetch = async (...a) => { try { return await f(...a); } finally { await new Promise((r) => setTimeout(r, 350)); } }; }"""
# What is wrong with an open tooltip: is its text inside its box, is the box inside the window and every box that
# clips it, and is nothing on top of it? It lets the pointer through, so that is changed while looking.
UNREADABLE = """(e) => { const r = e.getBoundingClientRect(), wrong = [];
  if (!r.width || !r.height) return ["not shown"];
  const all = document.createRange(); all.selectNodeContents(e);
  const t = all.getBoundingClientRect();
  if (t.left < r.left || t.right > r.right || t.top < r.top || t.bottom > r.bottom || e.scrollWidth > e.clientWidth) wrong.push("text outside its box");
  if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) wrong.push("outside the window");
  for (let p = e.parentElement; p; p = p.parentElement) {
    const s = getComputedStyle(p), q = p.getBoundingClientRect();
    if (p !== document.body && p !== document.documentElement && s.overflowX !== "visible" && (r.left < q.left || r.right > q.right || r.top < q.top || r.bottom > q.bottom)) wrong.push("clipped by " + (p.className || p.localName));
  }
  e.style.pointerEvents = "auto";
  for (let i = 0; i <= 8; i++) for (let j = 0; j <= 4; j++) {
    const x = r.left + 4 + (r.width - 8) * i / 8, y = r.top + 4 + (r.height - 8) * j / 4;
    if (!e.contains(document.elementFromPoint(x, y))) wrong.push(`covered at ${Math.round(x)}, ${Math.round(y)}`);
  }
  e.style.pointerEvents = "";
  return wrong.concat(wrong.length ? [JSON.stringify(r)] : []); }"""
STEPS: dict[str, tuple[str, object]] = {}


def step(name: str, title: str):
    def add(run):
        STEPS[name] = (title, run)
        return run
    return add


def other_type(a, b, at: str = "") -> str:
    """Where two equal values differ in type: 1, 1.0 and True are equal in Python, but not in a config file."""
    if isinstance(a, (list, tuple)):
        pairs = [(f"{at}[{i}]", x, y) for i, (x, y) in enumerate(zip(a, b))]
    elif isinstance(a, (dict, set, frozenset)):
        twin = {k: k for k in b}
        pairs = [(f"{at}[{k!r}]", k, twin[k]) for k in a]
        if isinstance(a, dict):
            pairs += [(f"{at}[{k!r}]", a[k], b[k]) for k in a]
    else:
        return "" if type(a) is type(b) else f"equal, but of another type{at and ' at ' + at}: expected {a!r}, got {b!r}"
    return next(filter(None, (other_type(x, y, where) for where, x, y in pairs)), "")


class Browser:
    def __init__(self, context, name: str) -> None:
        self.context, self.name, self.failed, self.errors = context, name, False, []
        self.expected_errors: list[str] = []  # parts of console errors that belong to the step
        self.answers: list[bool] = []  # for confirm(): True is OK, False is Cancel. One without an answer here is a failure
        self.questions: list[str] = []  # what confirm() asked
        context.on("page", self._watch)
        self.page = context.new_page()

    def _watch(self, page) -> None:
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and self.errors.append(m.text))
        page.on("dialog", self._confirm)

    def _confirm(self, dialog) -> None:
        self.questions.append(dialog.message)
        if not self.answers:
            self.t("no question from the browser itself", "", dialog.message)
        dialog.accept() if not self.answers or self.answers.pop(0) else dialog.dismiss()

    # ---- results ----
    def t(self, what: str, expected, actual) -> None:
        wrong = other_type(expected, actual) if expected == actual else f"expected {expected!r}, got {actual!r}"
        if not wrong:
            print(f"PASS {self.name} {what}", flush=True)
        else:
            self.failed = True
            print(f"FAIL {self.name} {what}: {wrong}".replace("\n", " ")[:290], flush=True)

    def ok(self, what: str, good: bool, actual="") -> None:
        """For a check without one expected value; `actual` is what a failure shows."""
        self.t(what, True, True if good else False if actual in ("", True) else actual)

    def shot(self, name: str) -> None:
        self.page.screenshot(path=SHOTS / f"{self.name}-{name}.png")

    # ---- files ----
    def write(self, name: str, value) -> None:
        """Replace a live file as somebody else would, without a backup or a log line. Text is written as it is."""
        if isinstance(value, str):
            (DATA / "cfg" / f"{name}.json").write_bytes(("\ufeff" + value).encode("utf-16-le"))
        else:
            put_json(DATA / "cfg" / f"{name}.json", value)

    def read(self, name: str):
        return json.loads((DATA / "cfg" / f"{name}.json").read_bytes().decode("utf-16"))

    def change(self, name: str, **settings) -> None:
        self.write(name, {**self.read(name), **settings})

    def seed(self, feature: str = ""):
        """Live files, presets and game server as after `qa_server.py reset FEATURE`, without a restart. Returns the fixture."""
        for old in (DATA / "presets").glob("*.json"):
            old.unlink()
        for name, value in LIVE.items():
            self.write(name, value)
        qa_server.preset("source", "source", "Source Preset", configs("SECRET", "spa", "GT3", 1, 23, 9700))
        self.docker("ok")
        qa_server.new_container()
        if feature:
            fixture = qa_server.load_feature(feature)
            fixture.seed(qa_server)
            return fixture

    def game(self, *what) -> str:
        """Let something happen on the game server: see "game" in qa_server.py. Returns what it prints."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            qa_server.game(*map(str, what))
        return out.getvalue().strip()

    def docker(self, mode: str) -> None:
        """Choose how the fake Docker behaves. seed() and the end of the step put it back to ok."""
        with contextlib.redirect_stdout(io.StringIO()):
            qa_server.docker(mode)

    def known_start(self) -> None:
        """Until the app knows which settings the game server started with: see "known" in qa_server.py. It takes
        up to fifteen seconds, if it is not so already. Call it after seed() or write()."""
        self.t("the app knows what the game server started with", "live", qa_server.known_start())

    # ---- the page ----
    def size(self, width: int, height: int = 800) -> None:
        self.page.set_viewport_size({"width": width, "height": height})

    def open(self, tab: str, page=None) -> None:
        page = page or self.page
        page.goto("about:blank")  # the same address again would not load the page again
        page.goto(f"{URL}/#{tab}")
        self.tab = tab
        if tab not in NO_SAVE_BAR:
            page.locator(f"#body-{tab} .save-bar").wait_for()

    def go(self, tab: str) -> None:
        """A click in the menu: the page is not loaded again."""
        self.page.locator(f'#nav [data-tab="{tab}"]').click()
        self.tab = tab
        if tab not in NO_SAVE_BAR:
            self.body(":is(.save-bar, .repair-warning)").first.wait_for()

    def body(self, selector: str, page=None):
        return (page or self.page).locator(f"#body-{self.tab} {selector}")

    def field(self, key: str, page=None):
        return self.body(f'[data-key="{key}"]', page)

    def shown(self, field, page=None) -> str:
        """What a field (its key or a locator) shows: the text of the chosen option, or what is typed."""
        return (self.field(field, page) if isinstance(field, str) else field).evaluate("(e) => e.localName === 'select' ? e.selectedOptions[0].textContent : e.value")

    def button(self, name: str, page=None):
        return self.body("button", page).filter(has_text=re.compile(f"^{re.escape(name)}$"))

    def save(self, page=None) -> None:
        """Press Save and wait until the answer is in."""
        self.button("Save", page).click()
        self.settled(page)

    def settled(self, page=None) -> None:
        """Until the answer to a save is in, or the question before it is open: the tab is then locked without saying "Saving…"."""
        (page or self.page).wait_for_function(
            "(tab) => { const b = document.getElementById('body-' + tab), n = b?.querySelector('.save-bar .muted');"
            " return n && (!b.inert || document.querySelector('dialog[open]')) && !/…$/.test(n.textContent) && !document.querySelector('dialog button:disabled'); }", arg=self.tab)

    def beside(self, page=None) -> str:
        return self.body(".save-bar .muted", page).text_content()

    def toast(self, page=None) -> list:
        """The text of the last toast, and "ok" (green) or "err" (red)."""
        return (page or self.page).evaluate("() => { const t = document.querySelector('#toast'); return [t.textContent, t.className.split(' ')[1]]; }")

    def above(self, page=None) -> list:
        """The texts of everything above the buttons Form and Advanced JSON."""
        return self.body("", page).first.evaluate(
            "(b) => { const all = [...b.children], at = all.findIndex((n) => [...n.querySelectorAll('button')].some((x) => x.textContent === 'Form')); return all.slice(0, at).map((n) => n.textContent); }")

    def focus(self, page=None) -> str:
        """The text or the name of what has the focus."""
        return (page or self.page).evaluate("() => { const a = document.activeElement; return a === document.body ? 'nothing' : a.getAttribute('aria-label') || a.textContent.slice(0, 60); }")

    def dialog(self, page=None):
        return (page or self.page).locator("dialog[open]")

    def title(self) -> str:
        return self.dialog().locator("h2").text_content()

    def texts(self) -> list:
        """The heading, paragraphs and list lines of the open dialog, from top to bottom; [] when there is none."""
        return self.dialog().locator("h2, p, li").all_text_contents()

    def agree(self) -> None:
        """Press Save in the question about what a save removes, and wait for the answer to the save. That can be another dialog."""
        yes = self.dialog().get_by_role("button", name="Save", exact=True)
        if not yes.count():
            raise AssertionError(f"no question with Save is open, but {self.texts()[:1] or 'no dialog'}")
        yes.click()
        self.settled()

    def choose(self, label: str, page=None) -> None:
        """Press a button of the dialog and wait until the dialog is gone and its work is done."""
        page = page or self.page
        self.dialog(page).get_by_role("button", name=label, exact=True).click()
        self.dialog(page).wait_for(state="detached")
        if self.tab not in NO_SAVE_BAR:
            self.settled(page)

    def card(self, title: str):
        """The card of a preset."""
        return self.body(".preset-card").filter(has=self.page.locator("strong").get_by_text(title, exact=True))

    def press(self, title: str, button: str) -> None:
        """Press a button on the card of a preset."""
        self.card(title).get_by_role("button", name=button, exact=True).click()

    def pick(self, doc: dict) -> None:
        """Open Import Preset and choose a file with this content."""
        self.button("Import Preset").click()
        self.dialog().locator("input[type=file]").set_input_files({"name": "file.json", "mimeType": "application/json", "buffer": json.dumps(doc).encode()})

    def unreadable(self, tip) -> list:
        """What keeps an open tooltip from being read as a whole."""
        return tip.evaluate(UNREADABLE)

    def sideways(self) -> list:
        """By how many pixels the page, the dialog and the parts of it that scroll are too wide."""
        return self.page.evaluate("() => [document.documentElement, ...document.querySelectorAll('dialog, dialog [tabindex]')].map((e) => e.scrollWidth - e.clientWidth)")

    def style(self, locator, name: str) -> str:
        return locator.evaluate("(e, name) => getComputedStyle(e)[name]", name)


def main() -> None:
    args = [a for a in sys.argv[1:] if a not in ("--show", "--slow")]
    if not args or not (Path(__file__).parent / "qa_steps" / f"{args[0]}.py").is_file():
        sys.exit(__doc__)
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        sys.exit("FAIL Playwright is not installed. Run: .venv/bin/pip install -r docs/qa_requirements.txt")
    if not alive("app"):  # something else may answer on this port
        sys.exit("FAIL the test copy is not running. Run: python3 docs/qa_server.py start")
    importlib.import_module(args[0])
    unknown = [a for a in args[1:] if a not in STEPS]
    if unknown:
        sys.exit(f"FAIL no such step: {' '.join(unknown)}. There are: {' '.join(STEPS)}")
    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob("*.png"):
        if old.stem.removeprefix("FAIL-").split("-")[0] in (args[1:] or STEPS):
            old.unlink()
    show, bad = "--show" in sys.argv, False
    how = {"headless": not show, "slow_mo": 400 if show else 0}
    with sync_playwright() as p:
        try:
            chrome = p.chromium.launch(channel="chrome", **how)
        except Error:
            try:
                chrome = p.chromium.launch(**how)
            except Error:
                sys.exit("FAIL no browser. Install Google Chrome, or run: .venv/bin/python -m playwright install chromium")
        signed_in = chrome.new_context()
        page = signed_in.new_page()
        page.goto(f"{URL}/login")
        page.fill("#username", USER)
        page.fill("#password", PASSWORD)
        page.click("button[type=submit]")
        if "/login" in page.url or "/new-password" in page.url:
            sys.exit(f"FAIL cannot sign in as {USER}. Run: python3 docs/qa_server.py reset")
        state = signed_in.storage_state()
        signed_in.close()
        for name in args[1:] or STEPS:
            title, run = STEPS[name]
            context = chrome.new_context(storage_state=state, viewport={"width": 1280, "height": 800})
            context.set_default_timeout(8000)
            if "--slow" in sys.argv:
                context.add_init_script(f"({SLOW})()")
            sign_in = (DATA / "auth.json").read_bytes()
            b = Browser(context, name)
            try:
                run(b)
            except Exception as e:  # noqa: BLE001 - one step that cannot run must not hide the others
                where = [f for f in traceback.extract_tb(e.__traceback__) if "qa_steps" in f.filename]
                b.failed = True
                print(f"FAIL {name} ({title}) stopped at line {where[-1].lineno if where else '?'}: {str(e).splitlines()[0][:200]}", flush=True)
            unexpected = [e for e in b.errors if not any(x in e for x in ("status of 409", *b.expected_errors))]  # 409: a refused save
            b.t("no errors in the console", [], unexpected)
            if b.failed:
                bad = True
                try:
                    b.page.screenshot(path=SHOTS / f"FAIL-{name}.png", timeout=3000)
                except Error:
                    pass
            context.close()
            b.docker("ok")
            (DATA / "auth.json").write_bytes(sign_in)  # a step may change the password
        chrome.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    use_app_python()
    sys.modules["qa_browser"] = sys.modules["__main__"]  # the steps import this very module
    main()
