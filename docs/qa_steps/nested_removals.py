"""Browser steps of docs/nested-removals-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from contextlib import contextmanager

from playwright.sync_api import Error

from qa_browser import *

EVENT = {"track": "monza", "ambientTemp": 24, "cloudLevel": 0.3, "rain": 0.1, "weatherRandomness": 2, "metaData": "League",
         "configVersion": 1, "sessions": [
             {"hourOfDay": 9, "dayOfWeekend": 1, "timeMultiplier": 1, "sessionType": "P", "sessionDurationMinutes": 45},
             {"hourOfDay": 10, "dayOfWeekend": 2, "timeMultiplier": 1, "sessionType": "Q", "sessionDurationMinutes": 15},
             {"hourOfDay": 14, "dayOfWeekend": 3, "timeMultiplier": 1, "sessionType": "R", "sessionDurationMinutes": 60}]}
LEFT = {**EVENT, "sessions": EVENT["sessions"][1:]}  # what deleted() saves
LONG = [f"setting{i:02}" + "x" * 61 for i in range(1, 15)]  # 14 names of 70 characters
TITLE, GOES, RESETS = "Save Race Weekend?", "⚠ Saving removes from this file:", "⚠ Saving resets what you deleted in Advanced JSON:"
QUESTION = [TITLE, GOES, "1 session"]


def puts(b) -> list:
    """Every save sent from now on."""
    seen: list = []
    b.page.on("request", lambda r: r.method == "PUT" and seen.append(r.url))
    return seen


def rewrite(b, change) -> None:
    """Change the settings in Advanced JSON."""
    b.button("Advanced JSON").click()
    area = b.body("textarea.editor")
    value = json.loads(area.input_value())
    change(value)
    area.fill(json.dumps(value, indent=2))


def deleted(b, file=EVENT, change=lambda v: v["sessions"].pop(0)) -> None:
    """Race Weekend with this file, and something deleted in the text."""
    b.write("event", file)
    b.open("event")
    rewrite(b, change)


def ask(b, want=None) -> None:
    """Press Save. Stops the step when no question comes."""
    b.save()
    said = b.texts()
    if said != (want or QUESTION):
        raise AssertionError(f"Save did not ask as expected: {said or 'no dialog'}")


ON_SAVE = "() => { const a = document.activeElement; return a.textContent === 'Save' && Boolean(a.closest('.save-bar')); }"


def on_save(b) -> bool:
    """The focus is on Save in the tab, not on a button of a dialog."""
    return b.page.evaluate(ON_SAVE)


def escape(b) -> bool:
    """Close the dialog with Escape. Does the focus go to Save in the tab? The browser reports the closing a few
    milliseconds after the dialog is gone, and only then can the page move the focus."""
    b.page.keyboard.press("Escape")
    b.dialog().wait_for(state="detached")
    try:
        b.page.wait_for_function(ON_SAVE, timeout=1000)
    except Error:
        return False
    return True


@step("W1", "Removed with ✕, and deleted in the text")
def w1(b):
    sent = puts(b)
    b.write("event", EVENT)
    b.open("event")
    b.body("#sessions-table tbody tr").first.get_by_role("button", name="✕").click()
    b.save()
    b.t("✕: no question, saved once", [[], [], 1, GOES_LIVE, LEFT], [b.texts(), b.questions, len(sent), b.beside(), b.read("event")])

    deleted(b)
    sent.clear()
    ask(b)
    b.page.wait_for_timeout(300)  # for a request that should not come
    b.t("text: nothing sent or written before the answer", [[], EVENT], [sent, b.read("event")])
    b.agree()
    b.t("text: saved once", [0, 1, GOES_LIVE, ["event saved", "ok"], LEFT], [b.dialog().count(), len(sent), b.beside(), b.toast(), b.read("event")])

    deleted(b)
    for view in ("Form", "Advanced JSON", "Form"):
        b.button(view).click()
    b.t("form: two sessions are left in it", 2, b.body("#sessions-table tbody tr").count())
    sent.clear()
    ask(b)
    b.page.wait_for_timeout(300)
    b.t("form: nothing sent or written before the answer", [[], EVENT], [sent, b.read("event")])
    b.agree()
    b.t("form: saved once", [0, 1, GOES_LIVE, LEFT], [b.dialog().count(), len(sent), b.beside(), b.read("event")])


LOOK = """(d) => { const r = (e) => { const x = e.getBoundingClientRect(); return { left: x.left, top: x.top, right: x.right, bottom: x.bottom, width: x.width, height: x.height }; };
  const parts = [...d.querySelectorAll("h2, p, li")].map((e) => { const x = document.createRange(); x.selectNodeContents(e); return Math.max(...[...x.getClientRects()].map((y) => y.right)); });
  return { top: d.scrollTop, over: d.scrollHeight - d.clientHeight, frame: r(d), end: Math.max(...parts), lists: [...d.querySelectorAll("ul")].map((e) => e.scrollHeight - e.clientHeight),
    buttons: [...d.querySelectorAll(".dialog-actions button")].map((b) => [b.textContent, r(b)]) }; }"""
STYLE = """(d) => { const of = (e, ...names) => { const s = getComputedStyle(e); return names.map((n) => s[n]); }, main = [...d.querySelectorAll("button")].find((b) => b.classList.contains("primary"));
  return { panel: of(d, "backgroundColor", "color", "borderTopColor", "borderTopWidth", "borderRadius", "paddingLeft", "paddingTop"), heading: of(d.querySelector("h2"), "color", "textTransform", "fontSize"),
    main: of(main, "backgroundColor", "color"), behind: [getComputedStyle(d, "::backdrop").backgroundColor] }; }"""


SIZES = ((1280, 800), (760, 800), (375, 800), (320, 800), (1280, 300), (375, 300))


@step("W2", "Look and size")
def w2(b):
    widths = {}  # of the import dialog, in each window
    for width, height in SIZES:
        b.size(width, height)
        b.open("presets")
        b.button("Import Preset").click()
        widths[width, height] = round(b.dialog().evaluate(LOOK)["frame"]["width"])
        if (width, height) == SIZES[0]:
            guide = b.dialog().evaluate(STYLE)
            b.shot("import")

    def both(v):
        del v["rain"], v["sessions"]

    def long(v):
        for name in LONG:
            del v[name]
    many = {**EVENT, **dict.fromkeys(LONG, 1)}
    cases = (("short", EVENT, lambda v: v["sessions"].pop(0), "Advanced JSON", QUESTION),
             ("both", EVENT, both, "Form", [TITLE, GOES, "1 setting: rain", RESETS, "1 setting: sessions"]),
             ("long", many, long, "Advanced JSON", [TITLE, GOES, f"14 settings: {', '.join(LONG[:10])} and 4 more"]))
    for width, height in SIZES:
        for name, file, change, view, want in cases:
            what = f"{width} x {height}, {name}"
            b.size(width, height)
            deleted(b, file, change)
            b.button(view).click()
            ask(b, want)
            at = b.dialog().evaluate(LOOK)
            frame, buttons = at["frame"], [r for _, r in at["buttons"]]
            b.t(f"{what}: as wide as the import dialog", widths[width, height], round(frame["width"]))
            b.ok(f"{what}: inside the window", frame["top"] >= 0 and frame["bottom"] <= height and frame["left"] >= 0 and frame["right"] <= width, frame)
            b.t(f"{what}: opens at its top, nothing sideways, no list scrolls", [0, [0, 0], [0] * len(at["lists"])], [at["top"], b.sideways(), at["lists"]])
            b.ok(f"{what}: no text sticks out", at["end"] <= frame["right"], [at["end"], frame["right"]])
            b.t(f"{what}: order of the buttons", ["Save", "Cancel"], [n for n, _ in at["buttons"]])
            save, cancel = buttons
            if width > 760:
                b.ok(f"{what}: buttons in one row, Save first", save["top"] == cancel["top"] and save["right"] < cancel["left"], buttons)
            else:
                b.ok(f"{what}: buttons below each other, Save first, full width, at least 44 px high", save["bottom"] <= cancel["top"] and min(save["width"], cancel["width"]) >= frame["width"] - 60
                     and round(save["width"]) == round(cancel["width"]) and min(save["height"], cancel["height"]) >= 44, buttons)
            if name == "long" and height == 300:
                b.ok(f"{what}: the dialog scrolls", at["over"] > 0, at["over"])
                b.dialog().evaluate("(d) => d.scrollTo(0, d.scrollHeight)")
                r = b.dialog().get_by_role("button", name="Cancel").bounding_box()
                b.ok(f"{what}: Cancel can be reached", r["y"] >= 0 and r["y"] + r["height"] <= height, r)
            if height == 800:
                b.t(f"{what}: like the import dialog", guide, b.dialog().evaluate(STYLE))
                b.t(f"{what}: yellow warnings", {YELLOW}, {b.style(x, "color") for x in b.dialog().locator("p").all()})
                b.shot(f"{width}-{name}")
            b.choose("Cancel")


@step("W3", "Keys and focus")
def w3(b):
    deleted(b)
    sent = puts(b)
    for key in ("Enter", "Space", "Escape"):
        ask(b)
        b.t(f"{key}: Cancel has the focus", "Cancel", b.focus())
        if key == "Escape":
            focus = escape(b)
        else:
            b.page.keyboard.press(key)
            b.dialog().wait_for(state="detached")
            focus = on_save(b)
        b.t(f"{key}: like Cancel, and Save in the tab has the focus", [[], EVENT, True], [sent, b.read("event"), focus])

    for key in ("Tab", "Shift+Tab"):
        ask(b)
        seen, inside = [], []
        for _ in range(7):
            b.page.keyboard.press(key)
            seen.append(b.focus())
            inside.append(b.page.evaluate("() => document.activeElement === document.body || Boolean(document.activeElement.closest('dialog'))"))
        # After the last button Chrome gives the focus to the browser itself, and the page reports none.
        b.t(f"{key}: reaches both buttons and nothing on the page behind", [["Cancel", "Save"], True], [sorted(set(seen) - {"nothing"}), all(inside)])
        b.choose("Cancel")
        b.t(f"{key}: a click on Cancel: Save in the tab has the focus", True, on_save(b))

    b.page.keyboard.press("Enter")
    b.t("Enter on Save in the tab asks", QUESTION, b.texts())
    b.t("Escape after that: Save in the tab has the focus", True, escape(b))
    for _ in range(15):  # a key that is held down is pressed again and again
        b.page.keyboard.down("Enter")
        b.page.wait_for_timeout(30)
    b.page.keyboard.up("Enter")
    b.page.wait_for_timeout(300)
    b.t("a held Enter on Save in the tab sends nothing", [[], EVENT], [sent, b.read("event")])
    if b.dialog().count():
        b.choose("Cancel")

    ask(b)
    b.page.keyboard.press("Shift+Tab")
    b.t("Shift+Tab leads to Save in the dialog", ["Save", False], [b.focus(), on_save(b)])
    b.page.keyboard.press("Enter")
    b.settled()
    b.t("Enter there saves once, and Save in the tab has the focus", [0, 1, LEFT, GOES_LIVE, True], [b.dialog().count(), len(sent), b.read("event"), b.beside(), on_save(b)])


@step("W4", "A click outside")
def w4(b):
    deleted(b)
    sent = puts(b)
    ask(b)
    frame, save = b.dialog().bounding_box(), b.button("Save").bounding_box()
    for what, x, y in (("in the corner of the window", 5, 5), ("beside the dialog", frame["x"] - 10, frame["y"] + 20), ("on Save in the tab", save["x"] + 5, save["y"] + 5)):
        b.page.mouse.click(x, min(y, 795))
        b.page.wait_for_timeout(200)
        b.t(f"{what}: nothing", [QUESTION, [], EVENT], [b.texts(), sent, b.read("event")])
    b.choose("Cancel")
    b.t("Cancel: the text stays", LEFT, json.loads(b.body("textarea.editor").input_value()))


@step("W5", "For screen readers")
def w5(b):
    def both(v):
        del v["rain"], v["sessions"]
    for what, change, view, want in (("one line", lambda v: v["sessions"].pop(0), "Advanced JSON", QUESTION),
                                     ("both groups", both, "Form", [TITLE, GOES, "1 setting: rain", RESETS, "1 setting: sessions"])):
        deleted(b, EVENT, change)
        b.button(view).click()
        ask(b, want)
        nodes = b.context.new_cdp_session(b.page).send("Accessibility.getFullAXTree")["nodes"]
        found = [n for n in nodes if n.get("role", {}).get("value") in ("dialog", "alertdialog") and not n.get("ignored")]
        b.t(f"{what}: one dialog", 1, len(found))
        name, said = (" ".join(str(found[0].get(k, {}).get("value", "")).split()) for k in ("name", "description"))
        b.t(f"{what}: its name is the heading", TITLE.lower(), name.lower())  # the browser may report the capitals of the style sheet
        at = [said.find(text) for text in want[1:]]
        b.ok(f"{what}: its description has every warning and line, in order", -1 not in at and at == sorted(at), said or "no description")
        b.choose("Cancel")


# ---- double clicks ----
WAYS = ("counted", "counted, slow", "each reported as the first", "taps")


@contextmanager
def way(b, how: str):
    """For two taps the page is that of a phone with a touch screen."""
    if how != "taps":
        yield
        return
    mine = b.page
    phone = b.context.browser.new_context(storage_state=b.context.storage_state(), viewport={"width": 375, "height": 800}, has_touch=True, is_mobile=True)
    phone.set_default_timeout(8000)
    phone.on("page", b._watch)
    b.page = phone.new_page()
    try:
        yield
    finally:
        if b.failed:
            b.shot("taps")
        phone.close()
        b.page = mine


def once(b, how: str, x: float, y: float) -> None:
    b.page.touchscreen.tap(x, y) if how == "taps" else b.page.mouse.click(x, y)


def twice(b, how: str, x: float, y: float) -> None:
    once(b, how, x, y)
    b.page.wait_for_timeout(700 if how == "counted, slow" else 100)
    if how.startswith("counted"):
        b.page.mouse.down(click_count=2)
        b.page.mouse.up(click_count=2)
    else:
        once(b, how, x, y)
    b.page.wait_for_timeout(400)


def middle(locator) -> tuple:
    locator.scroll_into_view_if_needed()
    r = locator.bounding_box()
    return r["x"] + r["width"] / 2, r["y"] + r["height"] / 2


@step("W6", "Double click on Save in the tab")
def w6(b):
    for how in WAYS:
        with way(b, how):
            for n, under in ((1, "Save"), (2, "Cancel")):
                what = f"{how}, {under} of the dialog under the pointer"
                deleted(b)
                x, y = middle(b.button("Save"))
                b.page.add_style_tag(content=f"dialog .dialog-actions button:nth-child({n}) {{ position: fixed; left: {x - 60}px; top: {y - 22}px; width: 120px; height: 44px; margin: 0; }}")
                sent = puts(b)
                twice(b, how, x, y)
                b.t(f"{what}: the dialog is open, nothing sent", [QUESTION, 1, [], EVENT], [b.texts(), b.dialog().count(), sent, b.read("event")])
                if not b.dialog().count():
                    raise AssertionError("there is no dialog to go on with")
                hit = b.page.evaluate("([x, y]) => document.elementFromPoint(x, y).textContent", [x, y])
                b.t(f"{what}: and it is there", under, hit)
                b.page.wait_for_timeout(300)
                once(b, how, x, y)  # a new click, at least 600 ms after the first one
                b.dialog().wait_for(state="detached")
                b.settled()
                b.t(f"{what}: a new click works", [1, LEFT] if under == "Save" else [0, EVENT], [len(sent), b.read("event")])


# A button of the page in the place of a button of the dialog. Outside the tab, which is locked during a save.
BEHIND = """([x, y]) => { const e = document.createElement("button"); window.got = [];
  e.style.cssText = `position: fixed; left: ${x - 60}px; top: ${y - 22}px; width: 120px; height: 44px; z-index: 9999`;
  for (const type of ["mousedown", "click"]) e.addEventListener(type, () => window.got.push(type));
  document.body.append(e); }"""


@step("W7", "Double click on Save and on Cancel in the dialog")
def w7(b):
    for how in WAYS:
        with way(b, how):
            for label in ("Save", "Cancel"):
                what = f"{how}, on {label}"
                deleted(b)
                sent = puts(b)
                ask(b)
                x, y = middle(b.dialog().get_by_role("button", name=label, exact=True))
                b.page.evaluate(BEHIND, [x, y])
                b.page.wait_for_timeout(600)  # the click on Save in the tab is over
                twice(b, how, x, y)
                b.settled()
                b.t(f"{what}: {'one save' if label == 'Save' else 'no save'}, no dialog", [1, LEFT, 0] if label == "Save" else [0, EVENT, 0], [len(sent), b.read("event"), b.dialog().count()])
                b.t(f"{what}: the button behind gets nothing, the focus is on Save in the tab", [[], True], [b.page.evaluate("() => window.got"), on_save(b)])
                b.page.wait_for_timeout(300)
                once(b, how, x, y)  # at least 600 ms after the first one
                b.page.wait_for_timeout(200)
                b.t(f"{what}: a new click reaches it", ["mousedown", "click"], b.page.evaluate("() => window.got"))


@step("W8", "Back and Forward while the dialog is open")
def w8(b):
    for forgotten in (False, True):
        what = "the file forgotten meanwhile" if forgotten else "back and forward"
        b.write("event", EVENT)
        b.open("bop")
        b.go("event")
        rewrite(b, lambda v: v["sessions"].pop(0))
        ask(b)
        read = []
        b.page.on("request", lambda r: r.method == "GET" and "/api/config/event" in r.url and read.append(r.url))
        for move, tab in ((b.page.go_back, "bop"), (b.page.go_forward, "event")):
            move()
            b.page.wait_for_function("(tab) => document.querySelector('.tab.active').id === 'tab-' + tab", arg=tab)
            if forgotten:
                b.page.evaluate("() => { delete loadedData.event; }")
        b.page.wait_for_timeout(300)  # for a request that should not come
        b.t(f"{what}: the dialog is still open, the tab is not loaded again", [QUESTION, []], [b.texts(), read])
        b.agree()
        b.t(f"{what}: saved is what the dialog was about", [0, LEFT], [b.dialog().count(), b.read("event")])
