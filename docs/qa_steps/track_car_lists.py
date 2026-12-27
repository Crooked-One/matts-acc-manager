"""Browser steps of docs/track-car-lists-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

TABS = ("settings", "event", "eventRules", "entrylist", "bop")
HTML = "<img src=x onerror=window.PWN=1>"
FORD = "Ford Mustang GT3"
CUSTOM = "99 (Custom Value)"


def in_json(b, value: dict):
    """Race Weekend with `value` typed in Advanced JSON. Returns the editor and its text."""
    b.open("event")
    b.button("Advanced JSON").click()
    area, text = b.body("textarea.editor"), json.dumps(value, indent=2)
    area.fill(text)
    return area, text


def first_car(b):
    b.open("bop")
    return b.body('tbody tr [data-role="car"]').first


def saved_car(b):
    return b.context.request.get(f"{URL}/api/config/bop").json()["entries"][0]["carModel"]


@step("W1", "Open and save unchanged")
def w1(b):
    b.seed("track_car_lists")
    before = {tab: b.read(tab) for tab in TABS}
    b.open(TABS[0])
    for tab in TABS:
        b.go(tab)
        b.save()
        b.t(f"{tab}: saved", "Saved ✓", b.beside())
        b.t(f"{tab}: the file holds the same", before[tab], b.read(tab))
    b.t("the HTML did not run and made no picture", ["undefined", 0], b.page.evaluate("() => [typeof window.PWN, document.querySelectorAll('#main img').length]"))


@step("W2", "Pick a car")
def w2(b):
    b.seed("track_car_lists")
    first_car(b).select_option(label=FORD)
    b.save()
    b.t("saved as a number", ["Saved ✓", 36], [b.beside(), saved_car(b)])


@step("W3", "Pick the custom value again")
def w3(b):
    b.seed("track_car_lists")
    car = first_car(b)
    car.select_option(label=FORD)
    b.save()
    b.t("first another car", 36, saved_car(b))
    b.t("the custom value is the last option", CUSTOM, car.locator("option").last.text_content())
    car.select_option(label=CUSTOM)
    b.save()
    b.t("99 is back, as a number", ["Saved ✓", 99], [b.beside(), saved_car(b)])


@step("W5", "The form after a save in Advanced JSON")
def w5(b):
    b.seed("track_car_lists")
    b.open("event")
    options = b.field("track").locator("option")
    b.t("before: the HTML is an option, as text", 1, sum(HTML in x for x in options.all_text_contents()))
    in_json(b, {**b.read("event"), "track": "new_track"})
    b.save()
    b.t("saved", ["Saved ✓", "new_track"], [b.beside(), b.read("event")["track"]])
    b.button("Form").click()
    b.t("the form is shown", True, b.field("track").is_visible())
    b.t("Track shows the new value", "new_track (Custom Value)", b.shown("track"))
    b.t("the HTML is no option any more", 0, sum("<img" in x for x in options.all_text_contents()))


@step("W6", "A save without a track")
def w6(b):
    b.expected_errors = ["status of 422"]  # the refused save
    b.seed("track_car_lists")
    before = b.read("event")
    area, text = in_json(b, {k: v for k, v in before.items() if k != "track"})
    b.answers = [True]
    b.button("Save").click()
    b.dialog().wait_for()
    b.t("asks first", ["Saving removes 1 setting from this file: track. Save anyway?"], b.questions)
    b.t("title", "Not saved", b.title())
    lines = b.dialog().locator("li").all_text_contents()
    b.ok("names the problem, and no other", len(lines) == 1 and lines[0].startswith("Race Weekend — track: is missing"), lines)
    b.choose("Close")
    b.t("the text stays in the editor", [True, text], [area.is_visible(), area.input_value()])
    b.t("the file is unchanged", before, b.read("event"))


# The tables of a tab: their width, whether the box that scrolls them sideways fits the page (null: there is
# no such box), and the lists that stick out of their cell.
TABLES = """(tab) => [...document.querySelectorAll(`#tab-${tab} table`)].map((t) => {
  let box = t.parentElement;
  while (box && !(/auto|scroll/.test(getComputedStyle(box).overflowX) && box.scrollWidth > box.clientWidth)) box = box.parentElement;
  const r = box?.getBoundingClientRect();
  return { width: t.offsetWidth, box: box && (box.className || box.localName), fits: r ? r.left >= 0 && r.right <= innerWidth : null,
    out: [...t.querySelectorAll("select")].filter((s) => s.getBoundingClientRect().right > s.closest("td").getBoundingClientRect().right + 0.5).length }; })"""


@step("W8", "Tables on a phone")
def w8(b):
    b.seed("track_car_lists")
    b.size(375, 812)
    b.open("dashboard")
    b.page.locator("#tab-dashboard").get_by_text(HTML).first.wait_for()  # the Track card: the data is there
    for tab, count in (("dashboard", 0), ("settings", 0), ("event", 1), ("eventRules", 0), ("entrylist", 5), ("bop", 1)):
        if tab != "dashboard":
            b.go(tab)
        b.t(f"{tab}: the page does not scroll sideways", 0, b.sideways()[0])
        tables = b.page.evaluate(TABLES, tab)
        b.t(f"{tab}: tables", count, len(tables))
        if not count:
            continue
        widths = [x["width"] for x in tables]
        if tab == "entrylist":
            b.ok(f"{tab}: wider than 900", min(widths) > 900, widths)
        else:
            b.t(f"{tab}: 520 wide", {520}, set(widths))
        b.t(f"{tab}: scrolls in a box that fits the page", [["drivers-scroll" if tab == "entrylist" else "main", True]] * count, [[x["box"], x["fits"]] for x in tables])
        b.t(f"{tab}: no list sticks out of its cell", 0, sum(x["out"] for x in tables))


# Answers to saves are held back until letGo().
HOLD = """() => { const f = window.fetch, held = new Promise((r) => (window.letGo = r));
  window.fetch = async (u, o) => { const r = await f(u, o); if (o?.method === "PUT") { window.arrived = true; await held; } return r; }; }"""


@step("W10", "The tab is locked while a save runs")
def w10(b):
    b.seed("track_car_lists")
    b.open("event")
    b.page.evaluate(HOLD)

    def press(locator):  # like a hand: at that place, whatever takes the click there
        locator.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
        r = locator.bounding_box()
        b.page.mouse.click(r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    temperature, area = b.field("ambientTemp"), b.body("textarea.editor")
    typed = temperature.input_value()
    b.field("track").select_option(label="Spa")
    press(b.button("Save"))

    def try_it(when):
        press(b.button("Advanced JSON"))
        b.t(f"{when}: Advanced JSON does nothing", [True, False], [temperature.is_visible(), area.is_visible()])
        press(temperature)
        b.page.keyboard.type("7")
        b.t(f"{when}: nothing is typed", typed, temperature.input_value())
        b.t(f"{when}: still saving", "Saving…", b.beside())
    try_it("during the save")
    b.page.wait_for_function("() => window.arrived")
    b.go("settings")
    b.t("another tab opens meanwhile", True, b.field("serverName").is_visible())
    b.field("serverName").press("End")
    b.page.keyboard.type("7")
    b.t("and can be used", "LIVE-server-name7", b.shown("serverName"))
    b.go("event")
    try_it("back in the tab")
    b.page.evaluate("() => letGo()")
    b.settled()
    b.t("saved", ["Saved ✓", "spa"], [b.beside(), b.read("event")["track"]])
    press(b.button("Advanced JSON"))
    b.t("afterwards Advanced JSON opens, with the new track", [True, "spa"], [area.is_visible(), json.loads(area.input_value())["track"]])
    press(b.button("Form"))
    b.t("the form shows the new track", [True, "Spa"], [temperature.is_visible(), b.shown("track")])
    press(temperature)
    b.page.keyboard.press("End")
    b.page.keyboard.type("7")
    b.t("the field can be typed in", typed + "7", temperature.input_value())


@step("W11", "A refused save with the keyboard")
def w11(b):
    b.expected_errors = ["status of 422"]  # the refused save
    b.seed("track_car_lists")
    before = b.read("event")
    area, text = in_json(b, {**before, "track": 7})
    b.page.keyboard.press("Tab")
    b.t("Tab leads to Save", "Save", b.focus())
    b.page.keyboard.press("Enter")
    b.dialog().wait_for()
    b.t("the dialog", "Not saved", b.title())
    b.page.keyboard.press("Escape")
    b.dialog().wait_for(state="detached")
    b.t("after Escape: the focus is on Save", "Save", b.focus())
    b.t("after Escape: the text is still there", [True, text], [area.is_visible(), area.input_value()])
    b.t("nothing saved", before, b.read("event"))
    area.fill(json.dumps({**before, "track": "spa"}))
    b.save()
    b.t("the second save works", ["Saved ✓", {**before, "track": "spa"}], [b.beside(), b.read("event")])
