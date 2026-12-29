"""Browser steps of docs/tab-switch-typing-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

MONZA = LIVE["event"]
SPA = {**MONZA, "track": "spa", "rain": 0.4}
BROKEN = '{ "track": "monza",, "rain": 0.1 }'
ERRORS = ["status of 422", "status of 500", "net::ERR_FAILED"]  # for a broken file, a failure, and what Slow.end() gives up
IS_BROKEN = {"message": "event.json is not valid JSON: old", "unreadable": {"line": 1, "column": 1, "text": "{ old", "version": "bytes-old"}}


class Slow:
    """Holds every request for this file until answer() lets it go, one by one."""

    def __init__(self, b, name: str) -> None:
        self.b, self.address, self.held, self.done = b, f"{URL}/api/config/{name}", [], set()
        b.page.evaluate("""(path) => { const f = window.fetch; window.answered = 0;
          window.fetch = async (to, ...o) => { try { return await f(to, ...o); } finally { if (to === path) answered++; } }; }""", f"/api/config/{name}")
        b.page.route(self.address, self.held.append)

    def wait(self, count: int) -> None:
        for _ in range(200):
            if len(self.held) >= count:
                return
            self.b.page.wait_for_timeout(25)
        raise AssertionError(f"expected {count} requests for {self.address}, got {len(self.held)}")

    def answer(self, n: int, status: int = 200, detail=None) -> None:
        """The server's own answer, with what the file holds now, or this one. Returns when the page has it."""
        self.done.add(n)
        if status == 200:
            self.held[n].continue_()
        else:
            self.held[n].fulfill(status=status, json={"detail": detail})
        self.b.page.wait_for_function("(n) => answered === n", arg=len(self.done))

    def end(self) -> None:
        for n, route in enumerate(self.held):
            if n not in self.done:  # only on an app that asks again
                route.abort()
        self.b.page.unroute(self.address)


def click(b, tab: str) -> None:
    """A click in the menu that does not wait for the tab to be filled."""
    b.page.locator(f'#nav [data-tab="{tab}"]').click()
    b.tab = tab


def unsaved(b) -> list:
    return b.page.evaluate("() => unsavedTabs()")


def reads(b, name: str) -> list:
    """Every request for this file from now on."""
    seen: list = []
    b.page.on("request", lambda r: r.method == "GET" and r.url == f"{URL}/api/config/{name}" and seen.append(r.url))
    return seen


def question(b) -> list:
    """The warnings about unsaved changes in the question before Source Preset is applied, which is then cancelled."""
    b.go("presets")
    b.card("Source Preset").wait_for()
    b.press("Source Preset", "Apply")
    b.dialog().get_by_role("button", name="No, Apply Only", exact=True).wait_for()
    found = [x for x in b.texts() if "Unsaved changes" in x]
    b.choose("Cancel")
    return found


def named(label: str) -> list:
    return [f"⚠ Unsaved changes in {label} will be lost if you select Yes or No. Cancel keeps them."]


LATE = [("succeeds with newer settings", 200, None), ("fails", 500, "Disk error"), ("finds a broken file", 422, IS_BROKEN)]


def slow_click(b, file, ready: str, typed) -> None:
    """One click on Race Weekend, two requests. `ready` is there after the first answer, `typed` types and returns
    how to read it. Then the second answer comes."""
    b.expected_errors = ERRORS
    for late, status, detail in LATE:
        for order, first, second in (("the first request first", 0, 1), ("the last request first", 1, 0)):
            what = f"then an answer that {late}, {order}"
            b.write("event", file)
            b.open("dashboard")
            slow = Slow(b, "event")
            click(b, "event")
            slow.wait(2)
            b.t(f"{what}: the click asks twice (§7). With one request this step proves nothing", 2, len(slow.held))
            slow.answer(first)
            b.body(ready).wait_for()
            value, read = typed()
            b.write("event", SPA)
            slow.answer(second, status, detail)
            b.page.wait_for_timeout(100)  # the page has the answer; for a change that should not come
            b.t(f"{what}: the typing stays and is unsaved", [value, ["Race Weekend"]], [read(), unsaved(b)])
            b.t(f"{what}: no error is shown", 0, b.body("").first.get_by_text("Could not load this file").count())
            click(b, "dashboard")
            click(b, "event")
            b.page.wait_for_timeout(200)
            b.t(f"{what}: also after another tab, without a new request", [value, 2], [read(), len(slow.held)])
            slow.end()


@step("W1", "A real click on a tab that loads slowly")
def w1(b):
    def typed():
        b.field("rain").fill("0.7")
        return "0.7", lambda: b.shown("rain") if b.field("rain").count() else "no field"
    slow_click(b, MONZA, '[data-key="rain"]', typed)


@step("W2", "The same with a broken file")
def w2(b):
    area = b.page.locator("#body-event textarea.editor")

    def typed():
        area.press("End")
        b.page.keyboard.type(" mine")
        return area.input_value()[:60], lambda: area.input_value()[:60] if area.count() else "no text"
    slow_click(b, BROKEN, "textarea.editor", typed)


@step("W3", "A broken file with the line ends of Windows")
def w3(b):
    b.expected_errors = ERRORS
    text = '{\r\n  "track": "monza",,\r\n  "rain": 0.1\r\n}'
    area = b.page.locator("#body-event textarea.editor")
    b.seed()
    b.write("event", text)
    b.open("event")
    b.t("the text field changes the line ends. Otherwise this step proves nothing", text.replace("\r\n", "\n"), area.input_value())
    b.t("untouched: not unsaved, and not named before an apply", [[], []], [unsaved(b), question(b)])
    seen = reads(b, "event")
    b.go("event")
    area.wait_for()
    b.ok("untouched: read again", len(seen) > 0, seen)
    b.go("dashboard")
    b.write("event", SPA)
    b.go("event")
    b.field("track").wait_for()
    b.t("untouched and fixed elsewhere: the normal form with the values of the file", ["Spa", 0], [b.shown("track"), b.body(".repair-warning").count()])

    b.write("event", text)
    b.open("event")
    area.press("End")
    b.page.keyboard.type(" ")
    mine = area.input_value()
    b.t("one space typed: named before an apply", named("Race Weekend"), question(b))
    seen.clear()
    b.go("event")
    b.page.wait_for_timeout(200)  # for a request that should not come
    b.t("one space typed: the text stays, the file is not read again", [mine, []], [area.input_value(), seen])
    area.evaluate("(e) => { e.focus(); const at = e.value.indexOf(',, ') + 3; e.setSelectionRange(at, at); }")
    b.page.keyboard.press("Backspace")
    b.t("the space taken out again: the text of the file, not unsaved", [text.replace("\r\n", "\n"), []], [area.input_value(), unsaved(b)])


@step("W4", "Typing for repair, and every way to another tab")
def w4(b):
    b.expected_errors = ERRORS
    broken = '{"entries": [{"track": "spa" "carModel": 3}]}'
    area = b.page.locator("#body-bop textarea.editor")
    b.seed()
    b.write("bop", broken)
    b.open("entrylist")
    b.go("bop")
    area.wait_for()
    at = broken.index(' "carModel"')
    area.evaluate("(e, at) => { e.focus(); e.setSelectionRange(at, at); }", at)
    b.page.keyboard.type(",")
    mine, seen = area.input_value(), reads(b, "bop")
    b.ok("typed", mine != broken, mine)

    def there(when: str) -> None:
        b.page.wait_for_timeout(200)  # for a request that should not come
        b.t(f"{when}: the text stays and can be seen, the file is not read again", [mine, True, []], [area.input_value(), area.is_visible(), seen])
    b.go("event")
    b.go("bop")
    there("the menu")
    for move, tab in ((b.page.go_back, "event"), (b.page.go_forward, "bop")):
        move()
        b.page.wait_for_function("(tab) => document.querySelector('.tab.active').id === 'tab-' + tab", arg=tab)
    there("Back and Forward")
    b.t("the question before an apply names the tab", named("Balance of Performance"), question(b))
    b.go("bop")
    there("an apply that was cancelled")
    b.save()
    b.body("#bop-table tbody tr").first.wait_for()
    b.t("Save: written, and the normal form", [["bop saved", "ok"], {"entries": [{"track": "spa", "carModel": 3}]}, False, []],
        [b.toast(), b.read("bop"), area.is_visible(), unsaved(b)])
