"""Browser steps of docs/failed-load-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from contextlib import contextmanager

from qa_browser import *

FAILED = "Could not load this file"


@contextmanager
def no_right_to_read(*names: str):
    """The app gets a server error for these files. The right comes back whatever happens."""
    paths = [DATA / "cfg" / f"{name}.json" for name in names]
    try:
        for path in paths:
            path.chmod(0o000)
        yield
    finally:
        for path in paths:
            path.chmod(0o644)


def files(*names: str) -> list:
    return [(DATA / "cfg" / f"{name}.json").read_bytes() for name in names]


def failed(b, what: str, reason: str) -> None:
    """The view of a tab that could not load its file, and nothing else in the tab."""
    box = b.body(".repair-warning")
    box.filter(has_text=reason).wait_for()
    b.t(f"{what}: the warning box, with the reason", [True, [FAILED, reason]], [box.is_visible(), box.locator("p").all_text_contents()])
    b.ok(f"{what}: it looks like a warning", b.style(box, "color") == YELLOW and b.style(box, "borderTopColor") == YELLOW, b.style(box, "color"))
    b.t(f"{what}: Try Again is the only button (no Form, Advanced JSON or Save)", ["Try Again"], b.body("button").all_text_contents())
    b.t(f"{what}: Try Again can be seen and used", [True, True], [b.button("Try Again").is_visible(), b.button("Try Again").is_enabled()])
    b.t(f"{what}: no fields", 0, b.body("input, select, textarea").count())


@step("W1", "Three files that cannot be read")
def w1(b):
    b.expected_errors = ["status of 500"]
    names = ("bop", "entrylist", "eventRules")
    for name in names:
        b.write(name, LIVE[name])
    before = files(*names)
    with no_right_to_read(*names):
        b.open("dashboard")
        for name in names:
            b.go(name)
            failed(b, name, "HTTP 500")
    b.t("the live files stay as they were", True, files(*names) == before)


@step("W2", "Try Again, and opening the tab again")
def w2(b):
    b.expected_errors = ["status of 500"]
    entries = copy.deepcopy(LIVE["entrylist"])
    entries["entries"][0]["raceNumber"] = 77
    b.write("entrylist", entries)
    b.write("eventRules", {**LIVE["eventRules"], "mandatoryPitstopCount": 3, "tyreSetCount": 7})
    with no_right_to_read("entrylist", "eventRules"):
        b.open("dashboard")
        for name in ("eventRules", "entrylist"):
            b.go(name)
            b.button("Try Again").wait_for()

    b.button("Try Again").click()
    number, first = b.body('[data-role="raceNumber"]'), b.body('[data-role="firstName"]')
    number.first.wait_for()
    b.t("Entry List, Try Again: the values of the file", [1, "77", "Live"], [number.count(), number.input_value(), first.input_value()])
    b.t("Entry List: the warning is gone", 0, b.body(".repair-warning").count())
    b.go("bop")
    b.go("eventRules")
    b.field("tyreSetCount").wait_for()
    b.t("Race Rules, opened again: the values of the file", ["3", "7"], [b.shown("mandatoryPitstopCount"), b.shown("tyreSetCount")])
    b.t("Race Rules: the warning is gone", 0, b.body(".repair-warning").count())
    for name in ("eventRules", "entrylist"):
        b.go(name)
        b.save()
        b.t(f"{name}: saved", ["Saved ✓", [f"{name} saved", "ok"]], [b.beside(), b.toast()])
    saved, rules = b.read("entrylist")["entries"], b.read("eventRules")
    b.t("the files keep their values", [1, 77, 3, 7], [len(saved), saved[0]["raceNumber"], rules["mandatoryPitstopCount"], rules["tyreSetCount"]])


@step("W3", "No connection")
def w3(b):
    b.expected_errors = ["status of 500"]
    b.write("bop", LIVE["bop"])
    for width in (1280, 375):
        b.size(width)
        with no_right_to_read("bop"):
            b.open("dashboard")
            b.go("bop")
            b.button("Try Again").wait_for()
        b.page.evaluate("""() => { window.fetch = async () => { throw new TypeError("Failed to fetch"); }; }""")
        b.button("Try Again").click()
        failed(b, f"{width} px", "Failed to fetch")
        b.t(f"{width} px: nothing sideways", [0], b.sideways())
        parts = [b.body(x).bounding_box() for x in (".repair-warning", "button")]
        b.ok(f"{width} px: the box and the button fit the width", all(r["x"] >= 0 and r["x"] + r["width"] <= width for r in parts), parts)
        b.t(f"{width} px: no text is cut off", True, b.body(".repair-warning").evaluate("(e) => e.scrollWidth <= e.clientWidth"))
