"""Browser steps of docs/entry-list-settings-test-plan.md, section 4. Run them with docs/qa_browser.py."""
from qa_browser import *

NO_ID = "No Steam ID: the server cannot recognize this driver."


def seeded(b, tab: str, width: int = 1280):
    """The test data of the plan and a fresh page. Returns the data."""
    data = b.seed("entry_list_settings")
    b.size(width)
    b.open(tab)
    return data


def car(b, number: int):
    return b.body("#entrylist-entries > *").nth(number - 1)


CENTER = "(e) => e.scrollIntoView({ block: 'center', inline: 'nearest' })"
PLACES = "(e) => JSON.stringify([...e.querySelectorAll('input, select')].map((x) => { const r = x.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }))"


def away(b) -> None:
    b.page.mouse.move(2, 2)


def warning_tooltip(b, at: str = "") -> None:
    """Car 2, driver 1: its tooltip by hover, by focus and by a click."""
    card = car(b, 2)
    icon = card.locator('tbody tr').first.locator('[data-role="noId"]')
    tip = icon.locator(".tip-text")
    away(b)
    icon.evaluate(CENTER)
    b.t(f"{at}closed at first", False, tip.is_visible())
    before = card.evaluate(PLACES)
    icon.hover()
    b.t(f"{at}by hover: the whole text", [NO_ID, []], [tip.text_content(), b.unreadable(tip)])
    b.t(f"{at}by hover: the fields do not move", before, card.evaluate(PLACES))
    away(b)
    b.t(f"{at}closes when the pointer leaves", False, tip.is_visible())

    card.locator("thead .tip-wrap").last.focus()  # what comes before the icon
    b.page.keyboard.press("Tab")
    b.t(f"{at}Tab reaches the icon", NO_ID, b.focus())
    b.t(f"{at}by focus: the whole text", [], b.unreadable(tip))
    b.page.keyboard.press("Tab")
    b.t(f"{at}closes when the focus leaves", False, tip.is_visible())

    elsewhere = card.locator("h2")
    elsewhere.click()
    icon.evaluate(CENTER)
    before = card.evaluate(PLACES)
    icon.click()
    b.t(f"{at}by click: the whole text", [], b.unreadable(tip))
    b.t(f"{at}by click: the fields do not move", before, card.evaluate(PLACES))
    away(b)
    elsewhere.click()
    b.t(f"{at}closes after a click elsewhere", False, tip.is_visible())


@step("W4", "The tooltip of the warning triangle in the first row")
def w4(b):
    seeded(b, "entrylist")
    warning_tooltip(b)


VALUES = "(e) => [...e.children].map((card) => [...card.querySelectorAll('input, select')].map((x) => x.type === 'checkbox' ? x.checked : x.localName === 'select' ? x.selectedOptions[0].textContent : x.value))"


def tab_to(b, field) -> None:
    for _ in range(40):
        b.page.keyboard.press("Tab")
        if field.evaluate("(e) => e === document.activeElement"):
            return
    raise AssertionError("Tab does not reach the field")


@step("W6", "The new fields with the keyboard only")
def w6(b):
    data = seeded(b, "entrylist")
    before = b.body("#entrylist-entries").evaluate(VALUES)
    card = car(b, 3)
    model, override, nation = (card.locator(f'[data-role="{role}"]') for role in ("customModel", "overrideInfo", "nationality"))
    unused = card.locator('[data-role="unusedHint"]')
    b.t("the line about unused names is there", True, unused.is_visible())
    card.locator("input").first.focus()
    tab_to(b, model)
    b.page.keyboard.type("of")  # not the arrow keys: on a Mac they open a menu that a hidden Chrome cannot show
    b.t("typing of finds Off", "Off", b.shown(model))
    tab_to(b, override)
    b.page.keyboard.press("Space")
    b.t("Space ticks the box, and the line goes", [True, False], [override.is_checked(), unused.is_visible()])
    tab_to(b, nation)
    b.page.keyboard.type("ger")
    b.t("typing ger finds Germany", "Germany", b.shown(nation))
    b.save()
    b.t("saved", GOES_LIVE, b.beside())
    b.open("entrylist")
    b.t("after the reload: Off, ticked, Germany", ["Off", True, "Germany"],
        [b.shown(model), override.is_checked(), b.shown(nation)])
    after = b.body("#entrylist-entries").evaluate(VALUES)
    b.t("no field of the other cars has changed", before[:2] + before[3:], after[:2] + after[3:])
    b.t("only the three fields of car 3 have changed", 3, sum(x != y for x, y in zip(before[2], after[2])))
    b.t("the file has the other cars as they were", data.ENTRIES[:2] + data.ENTRIES[3:], b.read("entrylist")["entries"][:2] + b.read("entrylist")["entries"][3:])


@step("W7", "The tips of the new fields")
def w7(b):
    seeded(b, "entrylist")
    card = car(b, 1)
    tips = {"Override Custom Car Model": card.locator(".field label"), "Override Driver Info": card.locator(".toggle-row label"), "Nationality": card.locator("thead th")}
    for name, heads in tips.items():
        head = heads.filter(has_text=re.compile(f"^{name}"))
        away(b)
        head.evaluate(CENTER)
        head.locator(".tip-icon").hover()
        tip = head.locator(".tip-text")
        b.ok(f"{name}: has a text", len(tip.text_content()) > 10, tip.text_content())
        b.t(f"{name}: can be read at full width", [], b.unreadable(tip))


# Puts a full Steam ID and ordinary names in the first row and measures its table.
TABLE = """() => {
  const row = document.querySelector("#entrylist-entries tbody tr"), table = row.closest("table");
  const card = document.querySelector("#entrylist-entries > *"), main = document.querySelector("main"), page = document.documentElement;
  const cut = Object.entries({ playerID: "S76561198888888888", firstName: "Christopher", lastName: "Fittipaldi", shortName: "FIT" }).filter(([role, value]) => {
    const input = row.querySelector(`[data-role="${role}"]`);
    input.value = value;
    return input.scrollWidth > input.clientWidth;
  }).map(([role]) => role);
  let box = table; // the part that can be seen: the table, or the box it scrolls in
  if (getComputedStyle(table.parentElement).overflowX === "auto") box = table.parentElement;
  return { cut, table: table.offsetWidth, box: box.clientWidth,
    outOfCard: Math.max(0, Math.round(box.getBoundingClientRect().right - card.getBoundingClientRect().right)),
    sideways: Math.max(page.scrollWidth - page.clientWidth, main.scrollWidth - main.clientWidth) };
}"""


@step("W8", "The driver table at six widths")
def w8(b):
    for width in (375, 768, 800, 1024, 1280, 1440):
        seeded(b, "entrylist", width)
        at = b.page.evaluate(TABLE)
        b.t(f"{width} px: nothing cut, nothing sticks out", [[], 0, 0], [at["cut"], at["outOfCard"], at["sideways"]])
        if width <= 1024:
            b.ok(f"{width} px: the table is wider than its box", at["table"] > at["box"], at)
        else:
            b.ok(f"{width} px: the table fits", at["table"] <= at["box"], at)
        if width == 375:
            b.ok("375 px: the table is wider than 900", at["table"] > 900, at)
        if width in (375, 768):
            box = car(b, 1).locator(".drivers-scroll")
            box.evaluate(CENTER)
            box.hover()
            b.page.mouse.wheel(2000, 0)
            b.page.wait_for_function("(e) => e.scrollLeft > 0 && Math.abs(e.scrollWidth - e.clientWidth - e.scrollLeft) < 2", arg=box.element_handle())
            end = box.evaluate("(e) => [e.querySelector('tbody tr td:last-child button').getBoundingClientRect().right <= e.getBoundingClientRect().right + 1,"
                               " document.documentElement.scrollLeft, document.querySelector('main').scrollLeft]")
            b.t(f"{width} px: the table scrolls to its end, the page does not", [True, 0, 0], end)
            warning_tooltip(b, f"{width} px: ")


@step("W9", "Session values that are not set")
def w9(b):
    seeded(b, "event")
    fields = {role: b.body("#sessions-table tbody tr").first.locator(f'[data-role="{role}"]') for role in ("hour", "dur", "mul")}
    look = lambda: [[f.input_value(), f.get_attribute("placeholder")] for f in fields.values()]  # noqa: E731
    b.t("hour, duration and multiplier are empty and say so", [["", "not set"]] * 3, look())
    b.t("the words can be seen", {True}, {f.evaluate("(e) => e.matches(':placeholder-shown')") for f in fields.values()})
    fields["hour"].fill("12")
    b.save()
    b.t("saved", GOES_LIVE, b.beside())
    b.open("event")
    b.t("after the reload only the hour is set", [["12", "not set"], ["", "not set"], ["", "not set"]], look())
    b.t("and in the file", {"sessionType": "P", "futureKey": [1], "hourOfDay": 12}, b.read("event")["sessions"][0])


@step("W10", "Preview of one change and of many")
def w10(b):
    for width in (1280, 375):
        seeded(b, "presets", width)

        def preview(label):
            b.press(label, "Preview")
            b.card(label).locator(".diff-note").wait_for()
            return b.card(label).locator(".preset-diff")

        box = preview("One Change")
        b.t(f"{width} px: one line, Argentina to Germany", ["Entry 1 › Driver 1 › NationalityArgentina→Germany"], box.locator(".diff-row").all_text_contents())
        box = preview("Many Changes")
        rows = box.locator(".diff-row")
        lines = box.locator(":scope > *").all_text_contents()
        more, total = re.fullmatch(r"…and (\d+) more", lines[-2]), re.match(r"(\d+) changes ", lines[-1])
        b.ok(f"{width} px: ends with the number of the others and of all", bool(more and total) and int(total[1]) == rows.count() + int(more[1]), lines[-2:])
        b.t(f"{width} px: <b> is shown as text", [True, 0], ["<b>Bold</b>" in box.inner_text(), box.locator("b").count()])
        b.t(f"{width} px: the text stays inside the box", 0, box.evaluate("(e) => e.scrollWidth - e.clientWidth"))
        out = box.evaluate("""(box) => { const edge = box.getBoundingClientRect().right;
          return [...box.querySelectorAll("*")].filter((e) => e.getBoundingClientRect().right > edge).map((e) => e.textContent); }""")
        b.t(f"{width} px: no part of a line sticks out", [], out)
        if width == 375:
            wrapped = lambda cls: box.locator(cls).evaluate_all("(all) => all.filter((e) => e.offsetHeight > 25).length")  # noqa: E731
            b.ok("375 px: there are old and new values that wrap", wrapped(".diff-old") > 0 and wrapped(".diff-new") > 0, [wrapped(".diff-old"), wrapped(".diff-new")])
        b.t(f"{width} px: the page does not scroll sideways", 0, b.sideways()[0])
