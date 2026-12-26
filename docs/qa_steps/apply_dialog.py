"""Browser steps of docs/apply-dialog-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

YES, NO, ONLY, CANCEL = CHOICES = ["Yes, Apply and Restart", "No, Apply Only", "Import Only", "Cancel"]
RED = "rgb(206, 71, 50)"
RESTART = "⚠ Selecting Yes will restart the server. Anyone connected will be disconnected and the current session will end."
LIST = "⚠ This preset has an entry list. It will replace your current one."
TICKS = ("⚠ Your current list has Server Admin ticks that this preset does not have. They will be lost. "
         "To restore them, tick your admins again in the Entry List tab and restart.")
FILE = {"format": "acc-manager-preset", "formatVersion": 1, "preset": {"name": "league-night", "label": "League Night"}, "configs": {
    "event": {"track": "suzuka", "sessions": [{"sessionType": "Q"}, {"sessionType": "R"}]},
    "entrylist": {"entries": [{"drivers": [{"playerID": "S76561198000000001"}]}]}}}


def seeded(b, width: int = 1280, height: int = 800) -> None:
    """The base test data and a fresh Presets tab."""
    b.seed()
    b.size(width, height)
    b.open("presets")
    b.body(".preset-card").first.wait_for()


def question(b) -> None:
    b.dialog().get_by_role("button", name=YES, exact=True).wait_for()


def ask_apply(b) -> None:
    b.press("Source Preset", "Apply")
    question(b)


def ask_import(b) -> None:
    b.pick(FILE)
    b.dialog().get_by_role("button", name="Import", exact=True).click()  # waits until it is enabled
    question(b)


def says(b) -> list:
    return [x for x in b.dialog().locator("p").all_text_contents() if x]


def rect(locator) -> dict:
    return locator.evaluate("(e) => { const r = e.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height }; }")


def buttons(b) -> list:
    """[text, place] of each button, in the order on screen."""
    all_ = [(x.text_content(), rect(x)) for x in b.dialog().locator("button").all()]
    return sorted(all_, key=lambda x: (round(x[1]["top"]), x[1]["left"]))


# The texts of the title, the lines and the buttons that cannot be seen as a whole, in the window and in the dialog.
UNSEEN = """(d) => { const f = d.getBoundingClientRect(), top = Math.max(0, f.top), end = Math.min(innerHeight, f.bottom);
  return [...d.querySelectorAll("h2, p, button")].filter((e) => { const r = e.getBoundingClientRect();
    return e.textContent && !(r.top >= top - 1 && r.bottom <= end + 1 && r.left >= Math.max(0, f.left) && r.right <= Math.min(innerWidth, f.right)); }).map((e) => e.textContent); }"""


def never_seen(b) -> list:
    """What the wheel does not bring into view on the way from the top to the end of the dialog."""
    d = b.dialog()
    box = rect(d)
    b.page.mouse.move((box["left"] + box["right"]) / 2, 100)
    left = set(d.evaluate(UNSEEN))
    while d.evaluate("(e) => e.scrollHeight - e.clientHeight - e.scrollTop > 1"):
        at = d.evaluate("(e) => e.scrollTop")
        b.page.mouse.wheel(0, 60)
        b.page.wait_for_function("([e, at]) => e.scrollTop > at", arg=[d.element_handle(), at])
        left &= set(d.evaluate(UNSEEN))
    return sorted(left)


@step("W1", "The question of an import on small screens")
def w1(b):
    for width, height in ((320, 568), (375, 812), (812, 375)):
        at = f"{width}×{height}"
        seeded(b, width, height)
        ask_import(b)
        d = b.dialog()
        b.t(f"{at}: opens at its top, Cancel has the focus", [0, CANCEL], [d.evaluate("(e) => e.scrollTop"), b.focus()])
        b.t(f"{at}: nothing sideways", [0, 0], b.sideways())
        found = buttons(b)
        b.t(f"{at}: order of the buttons", CHOICES, [n for n, _ in found])
        if width < 760:
            r = [r for _, r in found]
            room = d.evaluate("(e) => { const s = getComputedStyle(e); return e.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }")
            b.ok(f"{at}: stacked", all(x["bottom"] <= y["top"] for x, y in zip(r, r[1:])), r)
            b.ok(f"{at}: full width", all(abs(x["width"] - room) <= 1 for x in r), [room, [x["width"] for x in r]])
            b.ok(f"{at}: at least 44 px high", min(x["height"] for x in r) >= 44, [x["height"] for x in r])
        if width == 320:  # or the checks of the scrolling would say nothing
            b.ok(f"{at}: has to scroll", d.evaluate("(e) => e.scrollHeight - e.clientHeight") > 0)
        b.t(f"{at}: every line is there", [RESTART, LIST, TICKS], [x for x in says(b) if x.startswith("⚠")])
        b.t(f"{at}: every line and button can be reached", [], never_seen(b))


@step("W3", "The two questions at normal width")
def w3(b):
    seeded(b)
    for name, ask, labels, warnings in (("Apply", ask_apply, [YES, NO, CANCEL], [RESTART, LIST, TICKS]),
                                        ("Import", ask_import, CHOICES, [RESTART, LIST, TICKS])):
        ask(b)
        found, frame = buttons(b), rect(b.dialog())
        b.t(f"{name}: its buttons", labels, [n for n, _ in found])
        r = [r for _, r in found]
        apart = all(x["right"] <= y["left"] or x["bottom"] <= y["top"] for i, x in enumerate(r) for y in r[i + 1:])
        b.ok(f"{name}: they fit, in one row or wrapped", apart and all(x["left"] >= frame["left"] and x["right"] <= frame["right"] and x["bottom"] <= frame["bottom"] for x in r), [frame, r])
        b.t(f"{name}: nothing sideways", [0, 0], b.sideways())
        b.t(f"{name}: the warnings, each with a triangle", warnings, [x for x in says(b) if x.startswith("⚠")])
        yellow = [x.text_content() for x in b.dialog().locator("p").all() if x.text_content() and b.style(x, "color") == YELLOW]
        b.t(f"{name}: they are yellow, and nothing else is", warnings, yellow)
        b.t(f"{name}: only Yes is red", [YES], [x.text_content() for x in b.dialog().locator("button").all() if b.style(x, "backgroundColor") == RED])
        b.shot(name)
        b.choose(CANCEL)


@step("W9", "Unsaved changes in a tab")
def w9(b):
    seeded(b)
    b.open("event")
    b.field("ambientTemp").fill("31")
    b.page.evaluate("() => { window.samePage = true; }")
    b.go("presets")
    ask_apply(b)
    b.ok("the dialog names Race Weekend, in yellow", any(
        x.text_content().startswith("⚠ Unsaved changes in Race Weekend will be lost") and b.style(x, "color") == YELLOW for x in b.dialog().locator("p").all()), says(b))
    b.choose(NO)
    b.t("applied", "spa", b.read("event")["track"])
    b.go("event")
    b.field("ambientTemp").wait_for()
    b.t("the tab shows the values of the preset", ["Spa", "24"], [b.shown("track"), b.shown("ambientTemp")])
    b.t("without a page reload", True, b.page.evaluate("() => window.samePage === true"))


@step("W11", "Other dialogs on a phone")
def w11(b):
    b.expected_errors = ["status of 422"]  # the refused export and the refused save

    def look(title: str) -> None:
        d = b.dialog()
        d.wait_for()
        b.t(f"{title}: the dialog", title, b.title())
        b.t(f"{title}: one button", ["Close"], d.locator("button").all_text_contents())
        room = d.evaluate("(e) => { const s = getComputedStyle(e); return e.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight); }")
        r, frame = rect(d.locator("button")), rect(d)
        b.ok(f"{title}: full width, at least 44 px high", abs(r["width"] - room) <= 1 and r["height"] >= 44, [room, r])
        b.ok(f"{title}: in the middle, with little room beside it", abs(frame["left"] - (375 - frame["right"])) <= 1 and 0 < frame["left"] <= 20, frame)
        b.t(f"{title}: nothing sideways", [0, 0], b.sideways())
        b.t(f"{title}: all of it can be seen", [], never_seen(b))
        b.shot(title.replace(" ", "-"))
        b.choose("Close")

    seeded(b, 375, 812)
    bad = {**qa_server.configs("X", "spa", "GT3", 1, 23, 9700)["event"], "ambientTemp": "hot", "rain": 7}
    qa_server.preset("bad", "bad", "Bad", {"event": bad})
    b.open("presets")
    b.press("Bad", "Export")
    look("Preset not exported")
    b.open("event")
    b.field("rain").fill("7")
    b.button("Save").click()
    look("Not saved")
