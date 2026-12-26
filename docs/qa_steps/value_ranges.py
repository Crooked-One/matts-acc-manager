"""Browser steps of docs/value-ranges-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

OUTSIDE = {**LIVE["event"], "rain": 5, "weatherRandomness": 9}
PROBLEMS = ["Race Weekend — rain: must be a number from 0 to 1", "Race Weekend — weatherRandomness: must be a whole number from 0 to 7"]
BOP = {"entries": [{"track": "some_new_track", "carModel": 99, "ballastKg": 0, "restrictor": 0}]}


def refused(b) -> list:
    """Press Save and read the dialog: title, problems, last line."""
    b.button("Save").click()
    b.dialog().wait_for()
    return [b.title(), b.dialog().locator("li").all_text_contents(), b.dialog().locator("p").last.text_content()]


def values(b) -> list:
    return [b.shown("rain"), b.shown("weatherRandomness")]


@step("W1", "A warning above the form")
def w1(b):
    b.write("event", OUTSIDE)
    b.open("event")
    warning = b.body(".repair-warning")
    b.t("one warning, with both problems", [1, PROBLEMS], [warning.count(), warning.locator("li").all_text_contents()])
    at, form = warning.bounding_box(), b.body(".form-grid").first.bounding_box()
    b.ok("above the form", at["y"] + at["height"] <= form["y"], [at, form])
    b.t("the fields show the values", ["5", "9 (Custom Value)"], values(b))


@step("W2", "Save is refused")
def w2(b):
    b.expected_errors = ["status of 422"]  # the refused save
    b.write("event", OUTSIDE)
    b.open("event")
    b.t("the dialog", ["Not saved", PROBLEMS, "Your changes are still in the form."], refused(b))
    b.page.keyboard.press("Escape")
    b.dialog().wait_for(state="detached")
    b.t("after Escape: values and note", [["5", "9 (Custom Value)"], "⚠ Not Saved"], [values(b), b.beside()])
    b.t("nothing written", OUTSIDE, b.read("event"))


@step("W3", "Correct the values")
def w3(b):
    b.write("event", OUTSIDE)
    b.open("event")
    b.field("rain").fill("0.45")
    b.field("weatherRandomness").select_option(label="1 — realistic")
    b.button("Save").click()
    b.body(".repair-warning").wait_for(state="detached")  # the tab reloads
    b.body(".save-bar").wait_for()
    b.t("saved", [["event saved", "ok"], 0.45, 1], [b.toast(), b.read("event")["rain"], b.read("event")["weatherRandomness"]])
    b.t("nothing above, the new values", [[], ["0.45", "1 — realistic"]], [b.above(), values(b)])
    options = b.field("weatherRandomness").locator("option").all_text_contents()
    b.t("the list has no 9 any more", [8, []], [len(options), [x for x in options if x.startswith("9") or "Custom" in x]])


@step("W4", "A session hour that is no whole number")
def w4(b):
    b.expected_errors = ["status of 422"]  # the refused save
    first, *others = LIVE["event"]["sessions"]
    before = {**LIVE["event"], "sessions": [{**first, "hourOfDay": 9}, *others]}
    b.write("event", before)
    b.open("event")
    hour = b.body('[data-role="hour"]').first
    hour.fill("10.5")
    b.t("10.5 is refused", ["Not saved", ["Race Weekend — Session 1 › hourOfDay: must be a whole number from 0 to 23"]], refused(b)[:2])
    b.choose("Close")
    b.t("10.5 is still in the field, nothing written", ["10.5", before], [hour.input_value(), b.read("event")])
    hour.fill("10")
    b.save()
    b.t("10 is saved", ["Saved ✓", 10], [b.beside(), b.read("event")["sessions"][0]["hourOfDay"]])


@step("W5", "The lowest ballast")
def w5(b):
    b.write("bop", BOP)
    b.open("bop")
    ballast = b.body('[data-role="ballast"]').first
    ballast.fill("-40")
    b.save()
    b.t("-40 is saved", ["Saved ✓", -40], [b.beside(), b.read("bop")["entries"][0]["ballastKg"]])
    ballast.press("ArrowUp")
    b.t("the arrows work", "-39", ballast.input_value())
    for _ in range(20):  # a key that is held repeats
        b.page.keyboard.down("ArrowDown")
    b.page.keyboard.up("ArrowDown")
    b.t("the down arrow stops at -40", "-40", ballast.input_value())
    b.t("track and car", ["some_new_track (Custom Value)", "99 (Custom Value)"],
        [b.shown(b.body(f'[data-role="{x}"]').first) for x in ("track", "car")])


@step("W9", "The warning and a hint on a phone")
def w9(b):
    b.write("event", OUTSIDE)
    b.write("bop", BOP)
    b.write("settings", LIVE["settings"])
    b.size(375, 812)
    b.open("event")
    warning = b.body(".repair-warning")
    b.t("both problems", PROBLEMS, warning.locator("li").all_text_contents())
    drop = warning.locator("li").last.evaluate("(e) => { const r = document.createRange(); r.selectNodeContents(e); const y = [...r.getClientRects()].map((x) => x.top); return Math.max(...y) - Math.min(...y); }")
    b.ok("the longer line wraps", drop > 10, drop)
    at = warning.bounding_box()
    b.t("the warning fits the window", [True, 0], [at["x"] >= 0 and at["x"] + at["width"] <= 375, warning.evaluate("(e) => e.scrollWidth - e.clientWidth")])
    b.t("Race Weekend: the page does not scroll sideways", 0, b.sideways()[0])
    b.shot("warning")
    b.open("settings")
    b.t("Server: the page does not scroll sideways", 0, b.sideways()[0])
    hint = b.body(".field").filter(has=b.page.locator('[data-key="formationLapType"]')).locator(".tip-wrap")
    hint.focus()
    text = hint.locator(".tip-text")
    b.ok("the whole hint", text.text_content().startswith("3 = default, with position control") and text.text_content().endswith("does not describe other values"), text.text_content())
    b.t("the hint can be read", [], b.unreadable(text))
    b.t("with the hint: the page does not scroll sideways", 0, b.sideways()[0])
    b.shot("hint")
